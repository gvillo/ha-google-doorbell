"""Doorbell press events."""

from __future__ import annotations

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, EVENT_DOORBELL_RING
from .coordinator import GoogleDoorbellCoordinator
from .entity import GoogleDoorbellEntity

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up doorbell event entities."""
    coordinator: GoogleDoorbellCoordinator = entry.runtime_data
    async_add_entities(
        GoogleDoorbellEvent(coordinator, device)
        for device in coordinator.devices.values()
        if device.is_doorbell
    )


def camera_entity_id_for(hass: HomeAssistant, device_id: str) -> str | None:
    """Return the camera entity for a Google device ID."""
    for entity_id in hass.states.async_entity_ids("camera"):
        state = hass.states.get(entity_id)
        if state and state.attributes.get("google_device_id") == device_id:
            return entity_id
    return None


class GoogleDoorbellEvent(GoogleDoorbellEntity, EventEntity):
    """A doorbell ring event."""

    _attr_device_class = EventDeviceClass.DOORBELL
    _attr_event_types = ["ring"]
    _attr_name = "Doorbell"

    def __init__(self, coordinator: GoogleDoorbellCoordinator, device) -> None:
        """Initialize the event entity."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{device.id}_doorbell"
        self._last_marker = coordinator.ring_markers.get(device.id)
        self._armed = False

    @callback
    def _handle_coordinator_update(self) -> None:
        """Fire a ring when Foyer reports a new press marker."""
        marker = self.coordinator.ring_markers.get(self._device_id)
        if self._armed and marker and marker != self._last_marker:
            self._trigger_event("ring")
            camera_entity_id = camera_entity_id_for(self.hass, self._device_id)
            self.hass.bus.async_fire(
                EVENT_DOORBELL_RING,
                {
                    "device_id": self._device_id,
                    "entity_id": self.entity_id,
                    "camera_entity_id": camera_entity_id,
                },
            )
            camera = self.hass.data.get(DOMAIN, {}).get("cameras", {}).get(
                f"{self._device_id}_camera"
            )
            if camera is not None:
                self.hass.async_create_task(camera.async_wake())
        self._armed = True
        if marker is not None:
            self._last_marker = marker
        super()._handle_coordinator_update()
