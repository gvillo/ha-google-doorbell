"""Online status for Google Home doorbells and cameras."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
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
    """Set up online sensors."""
    coordinator: GoogleDoorbellCoordinator = entry.runtime_data
    async_add_entities(
        GoogleDoorbellOnlineSensor(coordinator, device)
        for device in coordinator.devices.values()
    )


class GoogleDoorbellOnlineSensor(GoogleDoorbellEntity, BinarySensorEntity):
    """Whether Google Home currently reports the device as online."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_name = "Online"

    def __init__(self, coordinator: GoogleDoorbellCoordinator, device) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{device.id}_online"

    @property
    def is_on(self) -> bool | None:
        """Return True when Google reports the device online."""
        state = self.coordinator.states.get(self._device_id)
        if state is None:
            return None
        return state.online
