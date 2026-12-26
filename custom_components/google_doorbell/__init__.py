"""Google Doorbell integration for Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .aiofoyer import FoyerAuthError, FoyerClient, FoyerError
from .const import CONF_FOYER_DEVICE_ID, CONF_FOYER_TOKEN, PLATFORMS
from .coordinator import GoogleDoorbellCoordinator

type GoogleDoorbellConfigEntry = ConfigEntry[GoogleDoorbellCoordinator]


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
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: GoogleDoorbellConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_reload_entry(
    hass: HomeAssistant, entry: GoogleDoorbellConfigEntry
) -> None:
    """Reload a config entry."""
    await hass.config_entries.async_reload(entry.entry_id)


# Imported so Home Assistant sees the platform list even if a checker looks here.
_PLATFORMS: list[Platform] = PLATFORMS
