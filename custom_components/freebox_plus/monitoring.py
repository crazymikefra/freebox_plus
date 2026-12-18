"""
Ce module fournit des fonctions d’obtention de données de surveillance depuis la Freebox et
une définition de capteurs pour l’interface d’affichage.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .api import FreeboxClient


async def _disks(client: FreeboxClient) -> dict:
    """Récupère la liste des disques et renvoie un dictionnaire id → disque."""
    result = await client.call("GET", "storage/disk/")
    if not result:
        return {}
    return {disk["id"]: disk for disk in result}


async def _ports(client: FreeboxClient) -> dict:
    """Récupère la liste des ports Ethernet et renvoie un dictionnaire id → port."""
    result = await client.call("GET", "switch/status/")
    if not result:
        return {}
    return {port["id"]: port for port in result}


async def _downloads(client: FreeboxClient) -> dict:
    """Récupère les statistiques de téléchargement.
    Renvoie un dictionnaire contenant la clé ``downloads`` ou un dictionnaire vide si
    aucune donnée n’est disponible.
    """
    result = await client.call("GET", "downloads/stats")
    if not result:
        return {}
    return {"downloads": result}


async def _freeplugs(client: FreeboxClient) -> dict:
    """Récupère les réseaux Freeplug et renvoie un dictionnaire id → membre."""
    result = await client.call("GET", "freeplug/")
    if not result:
        return {}
    members: dict = {}
    for network in result:
        for member in network.get("members", []):
            members[member["id"]] = member
    return members


async def _partitions(client: FreeboxClient) -> dict:
    result = await client.call("GET", "storage/disk/")
    return {p["id"]: p for d in result or [] for p in d.get("partitions", [])}

async def _sfp(client: FreeboxClient) -> dict:
    result = await client.call("GET", "sfp/status")
    return {"sfp": result} if result else {}

MONITORING_FETCHERS = {
    "partition": _partitions,
    "sfp": _sfp,
    "disk": _disks,
    "port": _ports,
    "downloads": _downloads,
    "freeplug": _freeplugs,
}


@dataclass(frozen=True)
class SensorModule:
    name: Callable[[dict], str]
    value: Callable[[dict], object]
    attributes: tuple[str, ...]
    icon: str
    unit: str | None = None
    # Attributs personnels : exposés seulement si l'option « show_caller » est active
    private: tuple[str, ...] = ()


SENSORS: dict[str, SensorModule] = {
    "disk": SensorModule(
        name=lambda d: f"Température disque {d['id']}",
        value=lambda d: d.get("temp") or None,
        attributes=("type", "model", "state", "spinning"),
        icon="mdi:harddisk",
        unit="°C",
    ),
    "port": SensorModule(
        name=lambda p: f"Port Ethernet {p['id']}",
        value=lambda p: p.get("link"),
        attributes=("speed", "duplex", "mode"),
        icon="mdi:ethernet",
    ),
    "downloads": SensorModule(
        name=lambda d: "Téléchargements actifs",
        value=lambda d: d.get("nb_tasks_active"),
        attributes=(
            "nb_tasks",
            "nb_tasks_downloading",
            "nb_tasks_seeding",
            "nb_tasks_error",
            "rx_rate",
            "tx_rate",
            "throttling_mode",
        ),
        icon="mdi:download",
    ),
    "freeplug": SensorModule(
        name=lambda f: f"Freeplug {f['id']}",
        value=lambda f: f.get("eth_port_status"),
        attributes=("net_role", "model", "rx_rate", "tx_rate", "eth_speed"),
        icon="mdi:lan",
    ),
    "partition": SensorModule(
            name=lambda p: f"Espace libre {p.get('label') or p['id']}",
            value=lambda p: round(p["free_bytes"] / 1e9, 1) if p.get("free_bytes") is not None else None,
            attributes=("total_bytes", "used_bytes", "free_bytes", "fstype", "state"),
            icon="mdi:harddisk",
            unit="GB",
        ),
        "sfp": SensorModule(
            name=lambda s: "Port SFP LAN",
            value=lambda s: None if s.get("present") is None else "absent" if not s["present"] else "up" if s.get("link") else "down",
            attributes=("present", "supported", "type", "power_good", "vendor_name", "part_number"),
            icon="mdi:expansion-card",
        ),
}
