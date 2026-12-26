"""Google Doorbell integration for Home Assistant."""

from __future__ import annotations

from pathlib import Path

import voluptuous as vol
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .aiofoyer import FoyerAuthError, FoyerClient, FoyerError
from .const import (
    CONF_FOYER_DEVICE_ID,
    CONF_FOYER_TOKEN,
    DOMAIN,
    EVENT_DOORBELL_SHOW,
    FRONTEND_URL,
    PLATFORMS,
)
from .coordinator import GoogleDoorbellCoordinator
from .panel import camera_entity_id_for

type GoogleDoorbellConfigEntry = ConfigEntry[GoogleDoorbellCoordinator]

SERVICE_CAMERA = vol.Schema({vol.Required("camera_entity_id"): cv.entity_id})


async def async_setup_entry(
    hass: HomeAssistant, entry: GoogleDoorbellConfigEntry
) -> bool:
    """Set up Google Doorbell from a config entry."""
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
    await _async_register_frontend(hass)
    _async_register_services(hass)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: GoogleDoorbellConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Serve the wall-panel card."""
    if hass.data.get(DOMAIN, {}).get("frontend"):
        return
    frontend = Path(__file__).parent / "frontend" / "google-doorbell-panel.js"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(FRONTEND_URL, str(frontend), cache_headers=False)]
    )
    hass.data.setdefault(DOMAIN, {})["frontend"] = True
    try:
        from homeassistant.components.frontend import add_extra_js_url

        add_extra_js_url(hass, FRONTEND_URL)
    except ImportError:
        pass


def _async_register_services(hass: HomeAssistant) -> None:
    """Register talkback and panel services once."""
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
            raise ValueError(f"No Google Doorbell camera {entity_id}")
        await camera.async_start_talkback()

    async def stop_talkback(call: ServiceCall) -> None:
        camera = _camera(call)
        if camera is None or not hasattr(camera, "async_stop_talkback"):
            return
        await camera.async_stop_talkback()

    async def show_panel(call: ServiceCall) -> None:
        entity_id = call.data["camera_entity_id"]
        state = hass.states.get(entity_id)
        device_id = state.attributes.get("google_device_id") if state else None
        hass.bus.async_fire(
            EVENT_DOORBELL_SHOW,
            {
                "device_id": device_id,
                "camera_entity_id": entity_id
                or camera_entity_id_for(hass, device_id or ""),
            },
        )

    hass.services.async_register(
        DOMAIN, "start_talkback", start_talkback, schema=SERVICE_CAMERA
    )
    hass.services.async_register(
        DOMAIN, "stop_talkback", stop_talkback, schema=SERVICE_CAMERA
    )
    hass.services.async_register(
        DOMAIN, "show_panel", show_panel, schema=SERVICE_CAMERA
    )


# Imported so Home Assistant sees the platform list even if a checker looks here.
_PLATFORMS: list[Platform] = PLATFORMS
