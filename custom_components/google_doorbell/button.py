"""Buttons that open the wall-panel doorbell overlay."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, EVENT_DOORBELL_SHOW
from .coordinator import GoogleDoorbellCoordinator
from .entity import GoogleDoorbellEntity
from .panel import camera_entity_id_for

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up show-panel buttons for doorbells."""
    coordinator: GoogleDoorbellCoordinator = entry.runtime_data
    async_add_entities(
        GoogleDoorbellShowButton(coordinator, device)
        for device in coordinator.devices.values()
        if device.is_doorbell
    )


class GoogleDoorbellShowButton(GoogleDoorbellEntity, ButtonEntity):
    """Open the doorbell overlay on wall panels running the panel card."""

    _attr_name = "Show on panel"
    _attr_icon = "mdi:doorbell-video"

    def __init__(self, coordinator: GoogleDoorbellCoordinator, device) -> None:
        """Initialize the button."""
        super().__init__(coordinator, device)
        self._attr_unique_id = f"{device.id}_show_panel"

    async def async_press(self) -> None:
        """Ask every open panel card to show this doorbell."""
        self.hass.bus.async_fire(
            EVENT_DOORBELL_SHOW,
            {
                "device_id": self._device_id,
                "camera_entity_id": camera_entity_id_for(self.hass, self._device_id),
                "domain": DOMAIN,
            },
        )
