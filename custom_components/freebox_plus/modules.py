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
from .confort import CONFORT_FETCHERS
from .domotique import DOMOTIQUE_FETCHERS
from .extra import EXTRA_FETCHERS
from .medias import MEDIA_FETCHERS
from .monitoring import MONITORING_FETCHERS
from .officiel import OFFICIEL_FETCHERS
from .reseau import RESEAU_FETCHERS, is_paused, set_pause

_LOGGER = logging.getLogger(__name__)


# --- Lectures ---------------------------------------------------------------


async def _redirections(client: FreeboxClient) -> dict:
    return {r["id"]: r for r in await client.call("GET", "fw/redir/") or []}


async def _dmz(client: FreeboxClient) -> dict:
    config = await client.call("GET", "fw/dmz/")
    return {"dmz": config} if config else {}


async def _wifi(client: FreeboxClient) -> dict:
    bss_list = await client.call("GET", "wifi/bss/") or []
    # L'activation d'une radio est un champ du point d'accès (wifi/ap/), pas du
    # réseau : le champ « enabled » du BSS n'a aucun effet sur la diffusion.
    # On ne garde que cet indicateur (le reste du point d'accès est sans intérêt).
    try:
        aps = {a["id"]: a for a in await client.call("GET", "wifi/ap/") or []}
    except FreeboxError:
        aps = {}
    for bss in bss_list:
        ap_enabled = (aps.get(bss.get("phy_id")) or {}).get("config", {}).get("enabled")
        if ap_enabled is not None:
            bss["ap_enabled"] = ap_enabled
    return {b["id"]: b for b in bss_list}


async def _set_radio(client: FreeboxClient, bss_id: str, on: bool):
    bss = await client.call("GET", f"wifi/bss/{bss_id}")
    return await client.call(
        "PUT", f"wifi/ap/{bss['phy_id']}", {"config": {"enabled": on}}
    )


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


# Identifiant : (nom affiché, chemin de l'API, champ booléen)
SERVICES: dict[str, tuple[str, str, str]] = {
    "ftp": ("Serveur FTP", "ftp/config/", "enabled"),
    "upnp_igd": ("UPnP IGD", "upnpigd/config/", "enabled"),
    "upnp_av": ("UPnP AV", "upnpav/config/", "enabled"),
    "samba_files": ("Partage de fichiers Windows", "netshare/samba/", "file_share_enabled"),
    "samba_print": ("Partage d'imprimante Windows", "netshare/samba/", "print_share_enabled"),
    "afp": ("Partage de fichiers Mac", "netshare/afp/", "enabled"),
    "airmedia": ("AirMedia", "airmedia/config/", "enabled"),
    "wifi_global": ("Wi-Fi général", "wifi/config/", "enabled"),
    "wifi_planning": ("Planification du Wi-Fi", "wifi/planning/", "use_planning"),
    "wps": ("WPS", "wifi/wps/config/", "enabled"),
    "standby_planning": ("Planification de la veille", "standby/config/", "use_planning"),
    "ledstrip_planning": ("Planification du bandeau LED", "ledstrip/planning/", "use_planning"),
    "led_strip": ("Bandeau LED", "lcd/config/", "led_strip_enabled"),
    "hide_wifi_key": ("Masquer la clé Wi-Fi à l'écran", "lcd/config/", "hide_wifi_key"),
    "hide_status_led": ("Masquer le voyant d'état", "lcd/config/", "hide_status_led"),
}

async def _services(client: FreeboxClient) -> dict:
    result: dict[str, dict] = {}
    errors: list[FreeboxError] = []
    for identifiant, (nom, chemin, champ) in SERVICES.items():
        try:
            config = await client.call("GET", chemin)
        except FreeboxError as err:
            if err.code is None:
                raise
            errors.append(err)
            continue
        if not config or champ not in config:
            continue
        result[identifiant] = {"label": nom, "enabled": config[champ]}
    if not result and errors:
        raise errors[0]
    return result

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
    "service": _services,
}


FETCHERS.update(MONITORING_FETCHERS)
FETCHERS.update(RESEAU_FETCHERS)
FETCHERS.update(CONFORT_FETCHERS)
FETCHERS.update(MEDIA_FETCHERS)
FETCHERS.update(DOMOTIQUE_FETCHERS)
FETCHERS.update(OFFICIEL_FETCHERS)
FETCHERS.update(EXTRA_FETCHERS)


async def fetch_all(
    client: FreeboxClient,
    failed: set[str],
    previous: dict[str, dict] | None = None,
) -> dict[str, dict]:
    """Lit tous les modules ; un module en échec n'arrête pas les autres.

    `failed` mémorise les modules en échec pour ne les signaler qu'une fois.
    `previous` : dernières données ; une erreur interne passagère de la box
    (`internal_error`, aléatoire sur la messagerie) garde la valeur connue.
    """
    data: dict[str, dict] = {}
    last_error: FreeboxError | None = None
    for key, fetch in FETCHERS.items():
        try:
            data[key] = await fetch(client)
        except FreeboxError as err:
            # Box injoignable ou accès révoqué : inutile d'insister
            if err.code in (None, "invalid_token"):
                raise
            if err.code == "internal_error" and key in (previous or {}):
                data[key] = previous[key]
                continue
            last_error = err
            if key not in failed:
                failed.add(key)
                _LOGGER.warning("Module %s indisponible : %s (%s)", key, err, err.code)
        except Exception as err:  # réponse de forme inattendue
            # Seul ce module est écarté. On ne journalise pas la réponse (secrets).
            if key not in failed:
                failed.add(key)
                detail = f"champ {err} absent" if isinstance(err, KeyError) else ""
                _LOGGER.warning(
                    "Module %s illisible : %s %s", key, type(err).__name__, detail
                )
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
        is_on=lambda b: b.get("ap_enabled", b.get("config", {}).get("enabled")),
        set=_set_radio,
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
    "service": SwitchModule(
        name=lambda s: s["label"],
        is_on=lambda s: s.get("enabled"),
        set=lambda c, i, on: c.call("PUT", SERVICES[i][1], {SERVICES[i][2]: on}),
        attributes=(),
        icon="mdi:server-network",
    ),
    "parental": SwitchModule(
        name=lambda p: f"Pause Internet {p['name']}",
        is_on=is_paused,
        set=set_pause,
        attributes=("current_mode",),
        icon="mdi:account-cancel",
    ),
}
