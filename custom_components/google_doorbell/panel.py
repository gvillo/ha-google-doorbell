"""Helpers for the wall-panel doorbell overlay."""

from __future__ import annotations

from homeassistant.core import HomeAssistant


def camera_entity_id_for(hass: HomeAssistant, device_id: str) -> str | None:
    """Return the camera entity for a Google device ID."""
    for entity_id in hass.states.async_entity_ids("camera"):
        state = hass.states.get(entity_id)
        if state and state.attributes.get("google_device_id") == device_id:
            return entity_id
    return None
