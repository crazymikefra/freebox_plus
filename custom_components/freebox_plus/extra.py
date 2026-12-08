from __future__ import annotations

from .api import FreeboxClient, FreeboxError
from .monitoring import SENSORS, SensorModule


async def _update(client: FreeboxClient) -> dict:
    status = await client.call("GET", "update/")
    if status:
        return {"update": {"state": status.get("state")}}
    return {}


async def _ddns(client) -> dict:
    result = {}
    errors = []
    providers = ("dyndns", "ovh", "noip")
    for provider in providers:
        try:
            status = await client.call("GET", f"connection/ddns/{provider}/status/")
        except FreeboxError as err:
            if err.code is None or err.code == "invalid_token":
                raise
            errors.append(err)
            continue
        if status and status.get("status") != "disabled":
            result[provider] = {
                "name": provider,
                "status": status.get("status"),
                "last_refresh": status.get("last_refresh"),
                "last_error": status.get("last_error"),
            }
    # Tout a échoué : le module est indisponible
    if len(errors) == len(providers):
        raise errors[0]
    return result


async def _wifi_pause(client) -> dict:
    state = await client.call("GET", "wifi/temp_disable")
    if state:
        return {"wifipause": {"remaining": state.get("remaining")}}
    return {}


EXTRA_FETCHERS = {"update": _update, "ddns": _ddns, "wifipause": _wifi_pause}

SENSORS["update"] = SensorModule(
    name=lambda s: "Mise à jour de la box",
    value=lambda s: s.get("state"),
    attributes=(),
    icon="mdi:update",
)
SENSORS["ddns"] = SensorModule(
    name=lambda s: f"DynDNS {s['name']}",
    value=lambda s: s.get("status"),
    attributes=("last_refresh", "last_error"),
    icon="mdi:dns",
)
SENSORS["wifipause"] = SensorModule(
    name=lambda s: "Coupure temporaire du Wi-Fi",
    value=lambda s: s.get("remaining"),
    attributes=(),
    icon="mdi:wifi-off",
    unit="s",
)
