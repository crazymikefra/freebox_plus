"""Module réseau."""

from __future__ import annotations

from collections import Counter

from .api import FreeboxClient


async def _parental(client: FreeboxClient) -> dict:
    controls = await client.call("GET", "network_control")  # type: ignore
    if not controls:
        return {}
    profiles = await client.call("GET", "profile")  # type: ignore
    names = {p["id"]: p.get("name") for p in profiles or []}
    result: dict = {}
    for c in controls:
        result[c["profile_id"]] = {
            "id": c["profile_id"],
            "name": names.get(c["profile_id"]) or str(c["profile_id"]),
            "override": c.get("override"),
            "override_mode": c.get("override_mode"),
            "current_mode": c.get("current_mode"),
        }
    return result


def _host_name(host: dict, mac: str) -> str:
    """Nom principal, sinon autre nom détecté, sinon fabricant, sinon MAC."""
    if host.get("primary_name"):
        return host["primary_name"]
    for other in host.get("names") or []:
        if other.get("name"):
            return other["name"]
    if host.get("vendor_name"):
        # La fin de l'adresse distingue les appareils d'un même fabricant
        return f"{host['vendor_name']} ({mac[-5:]})"
    return mac


async def _lan_hosts(client) -> dict:
    hosts = await client.call("GET", "lan/browser/pub/")  # type: ignore
    result: dict = {}
    for host in hosts or []:
        ident = host.get("l2ident") or {}
        if ident.get("type") != "mac_address" or not ident.get("id"):
            continue
        result[host["id"]] = {
            "mac": ident["id"],
            "name": _host_name(host, ident["id"]),
            "active": host.get("active"),
        }
    # Noms en double : la fin de l'adresse MAC les distingue
    count = Counter(item["name"] for item in result.values())
    for item in result.values():
        suffix = f"({item['mac'][-5:]})"
        if count[item["name"]] > 1 and not item["name"].endswith(suffix):
            item["name"] = f"{item['name']} {suffix}"
    return result


RESEAU_FETCHERS = {"parental": _parental, "lanhost": _lan_hosts}


def is_paused(control: dict) -> bool:
    return bool(control.get("override")) and control.get("override_mode") == "denied"


async def set_pause(client, profile_id, on: bool):
    # La box exige la liste des adresses MAC : on relit le profil et on la renvoie telle quelle
    path = f"network_control/{profile_id}"
    current = await client.call("GET", path) or {}
    keys = ("profile_id", "macs", "cdayranges", "override", "override_mode", "override_until")
    body = {key: current[key] for key in keys if key in current}
    body["override"] = on
    if on:
        body["override_mode"] = "denied"
        body["override_until"] = 0
    return await client.call("PUT", path, body)


async def wake(client, mac: str):
    return await client.call("POST", "lan/wol/pub/", {"mac": mac, "password": ""})
