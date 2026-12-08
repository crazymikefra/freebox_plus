from __future__ import annotations

from .api import FreeboxClient
from .monitoring import SENSORS, SensorModule

NUMBER_LABELS = {
    "brightness": "Luminosité de l'écran",
    "led_strip_brightness": "Luminosité du bandeau LED",
}

async def _lcd(client: FreeboxClient) -> dict:
    config = await client.call("GET", "lcd/config/")  # objet ou None
    return {
        key: {"label": label, "value": config[key]}
        for key, label in NUMBER_LABELS.items()
        if config and config.get(key) is not None
    }

async def _guest_keys(client: FreeboxClient) -> dict:
    keys = await client.call("GET", "wifi/custom_key/")  # liste ou None
    return {"guest": {"count": len(keys or [])}}

CONFORT_FETCHERS = {"lcd": _lcd, "guest": _guest_keys}

SENSORS["guest"] = SensorModule(
    name=lambda g: "Accès Wi-Fi invité actifs",
    value=lambda g: g.get("count"),
    attributes=(),
    icon="mdi:account-key",
)

async def set_number(client, key: str, value: float):
    return await client.call("PUT", "lcd/config/", {key: int(value)})
