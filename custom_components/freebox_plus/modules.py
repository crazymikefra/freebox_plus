"""Description des modules : lecture et commande, sans dépendance à HA.

Pour ajouter un module : écrire sa lecture (qui renvoie {id: objet}),
puis l'ajouter à FETCHERS et, s'il se commande, à SWITCHES.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import logging
from typing import Any

from .api import FreeboxClient, FreeboxError

_LOGGER = logging.getLogger(__name__)


# --- Lectures ---------------------------------------------------------------


async def _redirections(client: FreeboxClient) -> dict:
    return {r["id"]: r for r in await client.call("GET", "fw/redir/") or []}


async def _dmz(client: FreeboxClient) -> dict:
    config = await client.call("GET", "fw/dmz/")
    return {"dmz": config} if config else {}


async def _wifi(client: FreeboxClient) -> dict:
    return {b["id"]: b for b in await client.call("GET", "wifi/bss/") or []}


async def _vpn(client: FreeboxClient) -> dict:
    servers = {}
    for server in await client.call("GET", "vpn/") or []:
        name = server["name"]
        config = await client.call("GET", f"vpn/{name}/config/")
        servers[name] = {**server, "enabled": config.get("enabled")}
    return servers


async def _vms(client: FreeboxClient) -> dict:
    return {vm["id"]: vm for vm in await client.call("GET", "vm/") or []}


async def _leases(client: FreeboxClient) -> dict:
    leases = await client.call("GET", "dhcp/static_lease/") or []
    return {lease["id"]: lease for lease in leases}


async def _connection(client: FreeboxClient) -> dict:
    status = await client.call("GET", "connection/")
    return {"connection": status} if status else {}


async def _ftth(client: FreeboxClient) -> dict:
    status = await client.call("GET", "connection/ftth/")
    return {"ftth": status} if status else {}


def optical_power(status: dict, key: str) -> float | None:
    """Puissance optique en dBm (l'API la donne multipliée par 100)."""
    value = status.get(key)
    if value is None or not status.get("sfp_has_power_report"):
        return None
    return value / 100


FETCHERS: dict[str, Callable[[FreeboxClient], Awaitable[dict]]] = {
    "redir": _redirections,
    "dmz": _dmz,
    "wifi": _wifi,
    "vpn": _vpn,
    "vm": _vms,
    "dhcp": _leases,
    "connection": _connection,
    "ftth": _ftth,
}


async def fetch_all(client: FreeboxClient, failed: set[str]) -> dict[str, dict]:
    """Lit tous les modules ; un module en échec n'arrête pas les autres.

    `failed` mémorise les modules en échec pour ne les signaler qu'une fois.
    """
    data: dict[str, dict] = {}
    last_error: FreeboxError | None = None
    for key, fetch in FETCHERS.items():
        try:
            data[key] = await fetch(client)
        except FreeboxError as err:
            if err.code is None:  # box injoignable : inutile d'insister
                raise
            last_error = err
            if key not in failed:
                failed.add(key)
                _LOGGER.warning("Module %s indisponible : %s (%s)", key, err, err.code)
        else:
            failed.discard(key)
    if not data and last_error:
        raise last_error
    return data


# --- Commandes --------------------------------------------------------------


@dataclass(frozen=True)
class SwitchModule:
    name: Callable[[dict], str]
    is_on: Callable[[dict], bool | None]
    set: Callable[[FreeboxClient, Any, bool], Awaitable[Any]]
    attributes: tuple[str, ...]
    icon: str


def _redir_name(rule: dict) -> str:
    label = rule.get("comment") or (
        f"{rule.get('ip_proto')} {rule.get('wan_port_start')}"
    )
    return f"Redirection {label}"


def _wifi_name(bss: dict) -> str:
    ssid = bss.get("config", {}).get("ssid", bss["id"])
    return f"Wi-Fi {ssid} (radio {bss.get('phy_id')})"


SWITCHES: dict[str, SwitchModule] = {
    "redir": SwitchModule(
        name=_redir_name,
        is_on=lambda r: r.get("enabled"),
        set=lambda c, i, on: c.call("PUT", f"fw/redir/{i}", {"enabled": on}),
        attributes=(
            "id",
            "ip_proto",
            "wan_port_start",
            "wan_port_end",
            "lan_ip",
            "lan_port",
            "src_ip",
        ),
        icon="mdi:router-network",
    ),
    "dmz": SwitchModule(
        name=lambda d: "DMZ",
        is_on=lambda d: d.get("enabled"),
        set=lambda c, i, on: c.call("PUT", "fw/dmz/", {"enabled": on}),
        attributes=("ip",),
        icon="mdi:shield-off-outline",
    ),
    "wifi": SwitchModule(
        name=_wifi_name,
        is_on=lambda b: b.get("config", {}).get("enabled"),
        set=lambda c, i, on: c.call(
            "PUT", f"wifi/bss/{i}", {"config": {"enabled": on}}
        ),
        # Ne jamais exposer "config" : il contient la clé Wi-Fi
        attributes=("id", "phy_id"),
        icon="mdi:wifi",
    ),
    "vpn": SwitchModule(
        name=lambda s: f"Serveur VPN {s['name']}",
        is_on=lambda s: s.get("enabled"),
        set=lambda c, i, on: c.call("PUT", f"vpn/{i}/config/", {"enabled": on}),
        attributes=("type", "state", "connection_count"),
        icon="mdi:vpn",
    ),
    "vm": SwitchModule(
        name=lambda v: f"VM {v.get('name', v['id'])}",
        is_on=lambda v: v.get("status") in ("running", "starting"),
        # Arrêt propre (bouton ACPI), pas une coupure d'alimentation
        set=lambda c, i, on: c.call(
            "POST", f"vm/{i}/{'start' if on else 'powerbutton'}"
        ),
        attributes=("id", "status"),
        icon="mdi:monitor",
    ),
}
