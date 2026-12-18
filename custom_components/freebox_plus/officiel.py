from __future__ import annotations

from .api import FreeboxClient
from .monitoring import SENSORS, SensorModule


async def _temps(client: FreeboxClient) -> dict:
    system = await client.call("GET", "system/") or {}
    return {
        s["id"]: {
            "name": s.get("name") or s["id"],
            "value": s.get("value"),
        }
        for s in system.get("sensors") or []
        if s.get("id") is not None
    }


async def _fans(client: FreeboxClient) -> dict:
    system = await client.call("GET", "system/") or {}
    return {
        s["id"]: {
            "name": s.get("name") or s["id"],
            "value": s.get("value"),
        }
        for s in system.get("fans") or []
        if s.get("id") is not None
    }


async def _rates(client: FreeboxClient) -> dict:
    status = await client.call("GET", "connection/") or {}
    return {
        key: {
            "name": name,
            "value": round(status[field] / 1000, 1),
        }
        for key, name, field in (
            ("down", "Débit descendant", "rate_down"),
            ("up", "Débit montant", "rate_up"),
        )
        if status.get(field) is not None
    }


async def _calls(client: FreeboxClient) -> dict:
    log = await client.call("GET", "call/log/") or []
    missed = [c for c in log if c.get("type") == "missed" and c.get("new")]
    last = max(missed, key=lambda c: c.get("datetime", 0), default={})
    # Nom et numéro restent en mémoire ; le capteur ne les expose que si
    # l'option « show_caller » est active (données personnelles).
    return {
        "calls": {
            "missed": len(missed),
            "last_name": last.get("name"),
            "last_number": last.get("number"),
            "last_time": last.get("datetime"),
        }
    }


async def _voicemail(client: FreeboxClient) -> dict:
    messages = await client.call("GET", "call/voicemail/") or []
    unread = [m for m in messages if not m.get("read")]
    last = max(unread, key=lambda m: m.get("date", 0), default={})
    # Ni numéro ni identifiant : données personnelles
    return {
        "voicemail": {
            "unread": len(unread),
            "last_date": last.get("date"),
            "last_duration": last.get("duration"),
        }
    }

OFFICIEL_FETCHERS = {
    "temp": _temps,
    "fan": _fans,
    "rate": _rates,
    "calls": _calls,
    "voicemail": _voicemail,
}


SENSORS["temp"] = SensorModule(
    name=lambda s: s["name"],
    value=lambda s: s.get("value"),
    attributes=(),
    icon="mdi:thermometer",
    unit="°C",
)
SENSORS["fan"] = SensorModule(
    name=lambda s: s["name"],
    value=lambda s: s.get("value"),
    attributes=(),
    icon="mdi:fan",
    unit="RPM",
)
SENSORS["rate"] = SensorModule(
    name=lambda s: s["name"],
    value=lambda s: s.get("value"),
    attributes=(),
    icon="mdi:speedometer",
    unit="kB/s",
)
SENSORS["calls"] = SensorModule(
    name=lambda s: "Appels manqués",
    value=lambda s: s.get("missed"),
    attributes=("last_time",),
    private=("last_name", "last_number"),
    icon="mdi:phone-missed",
)


SENSORS["voicemail"] = SensorModule(
    name=lambda s: "Messages vocaux non lus",
    value=lambda s: s.get("unread"),
    attributes=("last_date", "last_duration"),
    icon="mdi:voicemail",
)

ACTIONS = {
    "reboot": (
        "Redémarrer la Freebox",
        "system/reboot/",
        "mdi:restart",
        "temp",
    ),
    "calls_read": (
        "Marquer les appels comme lus",
        "call/log/mark_all_as_read/",
        "mdi:phone-check",
        "calls",
    ),
}


async def run_action(client: FreeboxClient, key: str):
    return await client.call("POST", ACTIONS[key][1])
