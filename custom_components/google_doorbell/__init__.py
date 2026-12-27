"""Google Smart Home integration for Home Assistant."""

from __future__ import annotations

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .aiofoyer import FoyerAuthError, FoyerClient, FoyerError
from .const import CONF_FOYER_DEVICE_ID, CONF_FOYER_TOKEN, DOMAIN, PLATFORMS
from .coordinator import GoogleDoorbellCoordinator

type GoogleDoorbellConfigEntry = ConfigEntry[GoogleDoorbellCoordinator]

SERVICE_CAMERA = vol.Schema({vol.Required("camera_entity_id"): cv.entity_id})


async def async_setup_entry(
    hass: HomeAssistant, entry: GoogleDoorbellConfigEntry
) -> bool:
    """Set up Google Smart Home from a config entry."""
    session = async_create_clientsession(hass)
    client = FoyerClient(
        session,
        entry.data[CONF_FOYER_TOKEN],
        entry.data[CONF_FOYER_DEVICE_ID],
    )
    coordinator = GoogleDoorbellCoordinator(hass, entry, client)
    try:
        await coordinator.async_config_entry_first_refresh()
    except FoyerAuthError as err:
        raise ConfigEntryAuthFailed(str(err)) from err
    except FoyerError as err:
        raise ConfigEntryNotReady(str(err)) from err

    entry.runtime_data = coordinator
    _async_register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: GoogleDoorbellConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _async_register_services(hass: HomeAssistant) -> None:
    """Register talkback services once."""
    if hass.services.has_service(DOMAIN, "start_talkback"):
        return

    def _camera(call: ServiceCall):
        entity_id = call.data["camera_entity_id"]
        component = hass.data.get("camera")
        if component is None:
            return None
        return component.get_entity(entity_id)

    async def start_talkback(call: ServiceCall) -> None:
        camera = _camera(call)
        if camera is None or not hasattr(camera, "async_start_talkback"):
            raise ValueError(f"No Google Smart Home camera {call.data['camera_entity_id']}")
        await camera.async_start_talkback()

    async def stop_talkback(call: ServiceCall) -> None:
        camera = _camera(call)
        if camera is None or not hasattr(camera, "async_stop_talkback"):
            return
        await camera.async_stop_talkback()

    hass.services.async_register(
        DOMAIN, "start_talkback", start_talkback, schema=SERVICE_CAMERA
    )
    hass.services.async_register(
        DOMAIN, "stop_talkback", stop_talkback, schema=SERVICE_CAMERA
    )


# Imported so Home Assistant sees the platform list even if a checker looks here.
_PLATFORMS: list[Platform] = PLATFORMS
