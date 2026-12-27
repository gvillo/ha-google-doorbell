"""Config flow for Google Smart Home."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import SOURCE_REAUTH, SOURCE_RECONFIGURE, ConfigEntry
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
)

from .aiofoyer import (
    FoyerAuthError,
    FoyerClient,
    FoyerError,
    FoyerUnavailableError,
    Login,
    Tokens,
    start_login,
)
from .const import (
    CONF_FOYER_DEVICE_ID,
    CONF_FOYER_TOKEN,
    CONF_HOMES,
    CONF_REDIRECT,
    DOMAIN,
    LOGGER,
)

GOOGLE_ID_PREFIX = "google."


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a Google Home sign-in for doorbells and cameras."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow."""
        self._foyer_login: Login | None = None
        self._foyer_tokens: tuple[str, Tokens] | None = None
        self._homes: dict[str, str] = {}
        self._pending_entry: tuple[str, dict[str, Any]] | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlowHandler:
        """Return the options flow."""
        return OptionsFlowHandler()

    def _entry_being_updated(self) -> ConfigEntry | None:
        """Return the entry being reauthenticated or reconfigured, if any."""
        if self.source == SOURCE_REAUTH:
            return self._get_reauth_entry()
        if self.source == SOURCE_RECONFIGURE:
            return self._get_reconfigure_entry()
        return None

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Choose how to finish the Google Home sign-in."""
        if user_input:
            if user_input["method"] == "extension":
                return await self.async_step_google_home_extension()
            return await self.async_step_google_home()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required("method", default="extension"): vol.In(
                        {
                            "extension": "Use the Chrome Extension",
                            "manual": "Enter the callback manually",
                        }
                    ),
                }
            ),
        )

    async def async_step_google_home(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Sign in by pasting the Google Home callback."""
        return await self._async_google_home_form("google_home", user_input)

    async def async_step_google_home_extension(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Sign in with the callback captured by the extension."""
        return await self._async_google_home_form("google_home_extension", user_input)

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> FlowResult:
        """Restart sign-in after Google rejected the stored token."""
        return await self.async_step_user()

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Sign in again for an existing entry."""
        return await self.async_step_user()

    async def _async_google_home_form(
        self, step_id: str, user_input: dict[str, Any] | None
    ) -> FlowResult:
        """Start a Google Home sign-in, then swap the callback for tokens."""
        session = async_create_clientsession(self.hass)
        errors: dict[str, str] = {}
        if self._foyer_login is None:
            try:
                self._foyer_login = await start_login(session)
            except FoyerUnavailableError:
                errors["base"] = "cannot_connect"
            except FoyerError as err:
                LOGGER.error("Google Home sign-in failed: %s", err)
                errors["base"] = "unknown"
            if self._foyer_login is None:
                return self.async_show_form(
                    step_id=step_id,
                    data_schema=vol.Schema({vol.Required(CONF_REDIRECT): str}),
                    description_placeholders={
                        "login_url": "https://accounts.google.com"
                    },
                    errors=errors,
                )

        if user_input:
            pasted = user_input[CONF_REDIRECT].strip()
            try:
                if self._foyer_tokens is None or self._foyer_tokens[0] != pasted:
                    tokens = await self._foyer_login.finish(session, pasted)
                    self._foyer_tokens = (pasted, tokens)
                tokens = self._foyer_tokens[1]
                client = FoyerClient(session, tokens.refresh_token, tokens.device_id)
                homes = [home for home in await client.get_homes() if home.devices]
            except FoyerAuthError as err:
                LOGGER.debug("Google Home sign-in failed: %s", err)
                errors["base"] = "invalid_redirect"
            except FoyerUnavailableError:
                errors["base"] = "cannot_connect"
            except FoyerError as err:
                LOGGER.error("Google Home sign-in failed: %s", err)
                errors["base"] = "unknown"
            else:
                if homes:
                    self._homes = {home.id: home.name or home.id for home in homes}
                    return await self._async_finish_google_home(tokens)
                errors["base"] = "no_devices"

        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema({vol.Required(CONF_REDIRECT): str}),
            description_placeholders={"login_url": self._foyer_login.url},
            errors=errors,
        )

    async def _async_finish_google_home(self, tokens: Tokens) -> FlowResult:
        """Create or update the entry for this Google account."""
        await self.async_set_unique_id(f"{GOOGLE_ID_PREFIX}{tokens.account_id}")
        data = {
            CONF_FOYER_TOKEN: tokens.refresh_token,
            CONF_FOYER_DEVICE_ID: tokens.device_id,
        }
        email = tokens.email or "Google Home"
        entry = self._entry_being_updated()
        if entry is None:
            self._abort_if_unique_id_configured()
            title = f"Google Smart Home ({email})"
            if len(self._homes) > 1:
                self._pending_entry = (title, data)
                return await self.async_step_homes()
            return self.async_create_entry(title=title, data=data)

        self._abort_if_unique_id_mismatch(reason="wrong_account")
        return self.async_update_reload_and_abort(
            entry,
            unique_id=self.unique_id,
            data=data,
        )

    async def async_step_homes(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Let the user pick which homes to add."""
        errors: dict[str, str] = {}
        if user_input is not None:
            selected = user_input.get(CONF_HOMES) or []
            if not selected:
                errors["base"] = "no_homes_selected"
            elif self._pending_entry is not None:
                title, data = self._pending_entry
                return self.async_create_entry(
                    title=title,
                    data=data,
                    options={CONF_HOMES: selected},
                )

        options = [
            SelectOptionDict(value=home_id, label=name)
            for home_id, name in self._homes.items()
        ]
        return self.async_show_form(
            step_id="homes",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOMES, default=list(self._homes)): SelectSelector(
                        SelectSelectorConfig(
                            options=options,
                            multiple=True,
                            mode=SelectSelectorMode.LIST,
                        )
                    )
                }
            ),
            errors=errors,
        )


class OptionsFlowHandler(config_entries.OptionsFlow):
    """Change which homes this entry uses."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Show the homes currently known to the coordinator."""
        coordinator = getattr(self.config_entry, "runtime_data", None)
        homes = {}
        if coordinator and coordinator.data:
            homes = {
                home.id: home.name or home.id for home in coordinator.data["homes"]
            }
        if not homes:
            homes = {
                home_id: home_id
                for home_id in self.config_entry.options.get(CONF_HOMES, [])
            }

        if user_input is not None:
            selected = user_input.get(CONF_HOMES) or []
            if not selected:
                return self.async_show_form(
                    step_id="init",
                    data_schema=self._schema(homes),
                    errors={"base": "no_homes_selected"},
                )
            return self.async_create_entry(data={CONF_HOMES: selected})

        return self.async_show_form(step_id="init", data_schema=self._schema(homes))

    def _schema(self, homes: dict[str, str]) -> vol.Schema:
        """Build the homes selector."""
        current = self.config_entry.options.get(CONF_HOMES, list(homes))
        options = [
            SelectOptionDict(value=home_id, label=name)
            for home_id, name in homes.items()
        ]
        return vol.Schema(
            {
                vol.Required(CONF_HOMES, default=current): SelectSelector(
                    SelectSelectorConfig(
                        options=options,
                        multiple=True,
                        mode=SelectSelectorMode.LIST,
                    )
                )
            }
        )
