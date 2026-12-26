"""Doorbell press events.

Foyer trait names for chime presses are not confirmed in this repository yet.
The event entity is created so automations have a stable target once ring
detection is mapped from GetTraits or a push channel.
"""

from __future__ import annotations

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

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


class GoogleDoorbellEvent(GoogleDoorbellEntity, EventEntity):
    """A doorbell ring event. Ring detection is not mapped yet."""

    _attr_device_class = EventDeviceClass.DOORBELL
    _attr_event_types = ["ring"]
    _attr_name = "Doorbell"
    _attr_available = False

    def __init__(self, coordinator: GoogleDoorbellCoordinator, device) -> None:
        """Initialize the event entity."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{device.id}_doorbell"
