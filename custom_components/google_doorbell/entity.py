"""Shared entity helpers."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .aiofoyer import VideoDevice
from .const import ATTRIBUTION, DOMAIN, GOOGLE_HOME_WEB
from .coordinator import GoogleDoorbellCoordinator


class GoogleDoorbellEntity(CoordinatorEntity[GoogleDoorbellCoordinator]):
    """Base entity for a Google Home doorbell or camera."""

    _attr_attribution = ATTRIBUTION
    _attr_has_entity_name = True

    def __init__(
        self, coordinator: GoogleDoorbellCoordinator, device: VideoDevice
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._device_id = device.id

    @property
    def device(self) -> VideoDevice:
        """Return the latest discovery record for this device."""
        return self.coordinator.devices[self._device_id]

    @property
    def available(self) -> bool:
        """Return whether Google still lists the device."""
        if self._device_id not in self.coordinator.devices:
            return False
        state = self.coordinator.states.get(self._device_id)
        if state is None or state.online is None:
            return super().available
        return state.online

    @property
    def device_info(self) -> DeviceInfo:
        """Return Home Assistant device registry info."""
        device = self.device
        home = self.coordinator.home_for(device.id)
        return DeviceInfo(
            identifiers={(DOMAIN, device.id)},
            name=device.name or device.id,
            manufacturer=(device.manufacturer or "Google").title(),
            model=device.model,
            sw_version=device.software_version,
            suggested_area=device.room,
            configuration_url=GOOGLE_HOME_WEB,
            serial_number=device.nest_id,
        )
