from __future__ import annotations

from .api import FreeboxClient, FreeboxError
from .monitoring import SENSORS, SensorModule

# Throttling modes mapping
THROTTLING = {
    "schedule": "Selon la planification",
    "normal": "Débit normal",
    "slow": "Débit réduit",
    "hibernate": "En pause",
}

# Fetch throttling status
async def _throttle(client: FreeboxClient) -> dict:
    stats = await client.call("GET", "downloads/stats")
    if not stats:
        return {}
    mode = "schedule" if stats.get("throttling_is_scheduled") else stats.get("throttling_mode")
    return {"throttle": {"mode": mode}}

# Fetch PVR information
async def _pvr(client) -> dict:
    programmed = await client.call("GET", "pvr/programmed/") or []
    finished = await client.call("GET", "pvr/finished/") or []
    upcoming = sorted((p for p in programmed if p.get("state") == "waiting_start_time" and p.get("enabled")), key=lambda p: p.get("start", 0))
    suivant = upcoming[0] if upcoming else {}
    return {
        "pvr": {
            "programmed": len(upcoming),
            "finished": len(finished),
            "next_name": suivant.get("name"),
            "next_channel": suivant.get("channel_name"),
            "next_start": suivant.get("start"),
        }
    }

# Helper to build player API path
def player_path(player_id, api_version, suffix: str) -> str:
    major = str(api_version or "6").split(".")[0]
    return f"player/{player_id}/api/v{major}/{suffix}"

# Fetch player information
async def _players(client) -> dict:
    players = await client.call("GET", "player") or []
    result = {}
    for p in players:
        # Certaines entrées n'ont pas d'identifiant : rien à piloter
        if p.get("id") is None:
            continue
        item = {
            "name": p.get("device_name") or f"Player {p['id']}",
            "api_version": p.get("api_version"),
            "reachable": bool(p.get("reachable") and p.get("api_available")),
            "power_state": None,
            "volume": None,
            "mute": None,
        }
        if item["reachable"]:
            try:
                status = await client.call("GET", player_path(p["id"], item["api_version"], "status/")) or {}
                item["power_state"] = status.get("power_state")
                volume = await client.call("GET", player_path(p["id"], item["api_version"], "control/volume/")) or {}
                item["volume"] = volume.get("volume")
                item["mute"] = volume.get("mute")
            except FreeboxError as err:
                if err.code is None:
                    raise
        result[p["id"]] = item
    return result

# Mapping of fetchers
MEDIA_FETCHERS = {
    "throttle": _throttle,
    "pvr": _pvr,
    "player": _players,
}

# Register PVR sensor
SENSORS["pvr"] = SensorModule(
    name=lambda p: "Enregistrements TV programmés",
    value=lambda p: p.get("programmed"),
    attributes=("finished", "next_name", "next_channel", "next_start"),
    icon="mdi:record-rec",
)

# Set throttling mode
async def set_throttling(client, mode: str):
    return await client.call("PUT", "downloads/throttling", {"throttling": mode})

# Send command to player
async def player_command(client, player_id, api_version, cmd: str):
    return await client.call("POST", player_path(player_id, api_version, "control/mediactrl/"), {"cmd": cmd})

# Set player volume
async def player_volume(client, player_id, api_version, body: dict):
    return await client.call("PUT", player_path(player_id, api_version, "control/volume/"), body)
