from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from .const import DOMAIN

# 1) GROUPS mapping
GROUPS = {
    "firewall": "Freebox Pare-feu",
    "wifi": "Freebox Wi-Fi",
    "vpn": "Freebox VPN",
    "services": "Freebox Services",
    "lan": "Freebox Réseau local",
    "wol": "Freebox Wake-on-LAN",
    "box": "Freebox Boîtier",
    "player": "Freebox Player",
    "domotique": "Freebox Domotique",
    "presence": "Freebox Présence",
}

# 2) MODULE_GROUPS mapping
MODULE_GROUPS = {
    "redir": "firewall",
    "dmz": "firewall",
    "wifi": "wifi",
    "guest": "wifi",
    "vpn": "vpn",
    "service": "services",
    "downloads": "services",
    "port": "lan",
    "sfp": "lan",
    "freeplug": "lan",
    "dhcp": "lan",
    "parental": "lan",
    "lanhost": "wol",
    "lcd": "box",
    "disk": "box",
    "partition": "box",
    "vm": "box",
    "throttle": "services",
    "pvr": "services",
    "player": "player",
    "shutter": "domotique",
    "temp": "box",
    "fan": "box",
    "calls": "services",
    "voicemail": "services",
    "update": "box",
    "ddns": "services",
    "wifipause": "wifi",
    "presence": "presence",
}

# 3) SERVICE_GROUPS mapping for module "service"
SERVICE_GROUPS = {
    "wifi_planning": "wifi",
    "wps": "wifi",
    "standby_planning": "box",
    "ledstrip_planning": "box",
    "led_strip": "box",
    "hide_wifi_key": "box",
    "hide_status_led": "box",
    "wifi_global": "wifi",
}

# 4) group_of function
def group_of(module: str | None, item_id=None) -> str | None:
    if module == "service" and item_id in SERVICE_GROUPS:
        return SERVICE_GROUPS[item_id]
    return MODULE_GROUPS.get(module)

# 5) device_info function
def device_info(entry, module: str | None, item_id=None) -> DeviceInfo:
    group = group_of(module, item_id)
    if group is None:
        return DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id)},
            name="Freebox Plus",
            manufacturer="Free",
        )
    return DeviceInfo(
        identifiers={(DOMAIN, f"{entry.unique_id}_{group}" )},
        name=GROUPS[group],
        manufacturer="Free",
        via_device=(DOMAIN, entry.unique_id),
    )
