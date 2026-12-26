"""Poll Google Home for doorbells and cameras."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .aiofoyer import (
    DeviceState,
    FoyerAuthError,
    FoyerClient,
    FoyerError,
    Home,
    VideoDevice,
)
from .const import CONF_HOMES, DOMAIN, LOGGER, SCAN_INTERVAL_SECONDS
from .rings import ring_marker


class GoogleDoorbellCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Keep the Google Home graph and device traits fresh."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: FoyerClient,
    ) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=SCAN_INTERVAL_SECONDS),
            config_entry=entry,
        )
        self.client = client
        self.entry = entry
        self.ring_markers: dict[str, str] = {}

    @property
    def devices(self) -> dict[str, VideoDevice]:
        """Return discovered video devices keyed by Google ID."""
        if not self.data:
            return {}
        return self.data["devices"]

    @property
    def states(self) -> dict[str, DeviceState]:
        """Return the latest traits keyed by Google ID."""
        if not self.data:
            return {}
        return self.data["states"]

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch homes, filter to the selected ones, and read traits."""
        try:
            homes = await self.client.get_homes()
            selected = self.entry.options.get(CONF_HOMES)
            if selected:
                homes = [home for home in homes if home.id in selected]
            devices = {
                device.id: device for home in homes for device in home.devices
            }
            states = await self.client.get_states(homes)
        except FoyerAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FoyerError as err:
            raise UpdateFailed(str(err)) from err
        for device_id, state in states.items():
            marker = ring_marker(state.raw)
            if marker is not None:
                self.ring_markers[device_id] = marker
        await self._async_poll_doorbell_timeline(devices)
        return {"homes": homes, "devices": devices, "states": states}

    async def _async_poll_doorbell_timeline(
        self, devices: dict[str, VideoDevice]
    ) -> None:
        """Read recent doorbell presses from the Foyer camera timeline."""
        for device in devices.values():
            if not device.is_doorbell:
                continue
            ids = (*(device.stream_ids or (device.stream_device_id,)), device.id)
            try:
                events = await self.client.list_doorbell_events(ids)
            except FoyerError as err:
                LOGGER.debug("Doorbell timeline failed for %s: %s", device.name, err)
                continue
            if not events:
                continue
            latest = events[-1]
            self.ring_markers[device.id] = (
                f"timeline:{latest['track_id']}:{latest['start_ms']}"
            )

    def home_for(self, device_id: str) -> Home | None:
        """Return the home that currently lists this device."""
        if not self.data:
            return None
        for home in self.data["homes"]:
            if any(device.id == device_id for device in home.devices):
                return home
        return None
