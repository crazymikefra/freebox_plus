"""Appairage avec la Freebox depuis l'interface."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, OptionsFlow
from homeassistant.core import callback
from homeassistant.const import CONF_HOST
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FreeboxClient, FreeboxError
from .const import CONF_APP_TOKEN, CONF_SHOW_CALLER, DEFAULT_HOST, DOMAIN


class FreeboxPlusConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return FreeboxPlusOptionsFlow()

    def __init__(self) -> None:
        self._client: FreeboxClient | None = None
        self._host = DEFAULT_HOST
        self._token = ""
        self._track_id = 0

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            self._host = user_input[CONF_HOST]
            self._client = FreeboxClient(
                async_get_clientsession(self.hass), self._host
            )
            try:
                info = await self._client.discover()
                await self.async_set_unique_id(info["uid"])
                self._abort_if_unique_id_configured()
                (
                    self._token,
                    self._track_id,
                ) = await self._client.request_authorization()
            except (FreeboxError, KeyError):
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_link()

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_HOST, default=self._host): str}
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data):
        """Accès révoqué sur la box : refaire l'appairage."""
        self._host = entry_data[CONF_HOST]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input=None):
        errors = {}
        if user_input is not None:
            self._client = FreeboxClient(
                async_get_clientsession(self.hass), self._host
            )
            try:
                info = await self._client.discover()
                await self.async_set_unique_id(info["uid"])
                self._abort_if_unique_id_mismatch(reason="wrong_device")
                (
                    self._token,
                    self._track_id,
                ) = await self._client.request_authorization()
            except (FreeboxError, KeyError):
                errors["base"] = "cannot_connect"
            else:
                return await self.async_step_link()

        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({}), errors=errors
        )
    async def async_step_link(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                status = await self._client.authorization_status(self._track_id)
            except FreeboxError:
                errors["base"] = "cannot_connect"
            else:
                if status == "granted":
                    if self.source == SOURCE_REAUTH:
                        return self.async_update_reload_and_abort(
                            self._get_reauth_entry(),
                            data_updates={CONF_APP_TOKEN: self._token},
                        )
                    return self.async_create_entry(
                        title="Freebox Plus",
                        data={
                            CONF_HOST: self._host,
                            CONF_APP_TOKEN: self._token,
                        },
                    )
                if status != "pending":
                    return self.async_abort(reason="refused")
                errors["base"] = "pending"

        return self.async_show_form(
            step_id="link", data_schema=vol.Schema({}), errors=errors
        )


class FreeboxPlusOptionsFlow(OptionsFlow):
    """Options : afficher le nom et le numéro du dernier appel manqué."""

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SHOW_CALLER,
                        default=self.config_entry.options.get(CONF_SHOW_CALLER, False),
                    ): bool
                }
            ),
        )
