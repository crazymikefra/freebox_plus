from __future__ import annotations

import secrets
import string
import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, Unauthorized
from homeassistant.helpers import config_validation as cv

from .api import FreeboxError
from .const import DOMAIN

DISABLE_WIFI_SCHEMA = vol.Schema({
    vol.Required("minutes"): vol.All(vol.Coerce(int), vol.Range(min=0, max=1440)),
    vol.Optional("keep"): vol.In(["2d4g", "5g", "6g"])
})
GUEST_SCHEMA = vol.Schema({
    vol.Required("description"): cv.string,
    vol.Required("hours"): vol.All(vol.Coerce(int), vol.Range(min=1, max=168)),
    vol.Optional("max_users", default=1): vol.All(vol.Coerce(int), vol.Range(min=1, max=127)),
    vol.Optional("full_access", default=False): cv.boolean
})

def async_register_actions(hass: HomeAssistant) -> None:
    async def _call(call: ServiceCall, method: str, path: str, body: dict):
        # Réservé aux administrateurs (les automatisations n'ont pas d'user_id)
        if call.context.user_id:
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None or not user.is_admin:
                raise Unauthorized(context=call.context)
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise HomeAssistantError("Freebox Plus n'est pas configurée")
        coordinator = entries[0].runtime_data
        try:
            result = await coordinator.client.call(method, path, body)
        except FreeboxError as err:
            raise HomeAssistantError(f"{err} ({err.code})") from err
        await coordinator.async_request_refresh()
        return result

    async def disable_wifi(call: ServiceCall) -> None:
        body = {"duration": call.data["minutes"] * 60}
        if "keep" in call.data:
            body["keep"] = call.data["keep"]
        await _call(call, "POST", "wifi/temp_disable", body)

    async def create_guest_access(call: ServiceCall) -> ServiceResponse:
        key = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(16))
        body = {
            "description": call.data["description"],
            "key": key,
            "max_use_count": call.data["max_users"],
            "duration": call.data["hours"] * 3600,
            "access_type": "full" if call.data["full_access"] else "net_only"
        }
        result = await _call(call, "POST", "wifi/custom_key/", body)
        return {"key": key, "id": (result or {}).get("id")}

    hass.services.async_register(DOMAIN, "disable_wifi", disable_wifi, schema=DISABLE_WIFI_SCHEMA)
    hass.services.async_register(DOMAIN, "create_guest_access", create_guest_access, schema=GUEST_SCHEMA, supports_response=SupportsResponse.ONLY)
