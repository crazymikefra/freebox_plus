"""Module domotique.

Ce module expose des fonctions utilitaires pour interagir avec les
volets (shutters) via l'API Freebox.
"""

from __future__ import annotations

from .api import FreeboxClient

# ---------------------------------------------------------------------------
# Fonctions internes
# ---------------------------------------------------------------------------

async def _shutters(client: FreeboxClient) -> dict:
    """Récupère les volets (shutters) disponibles.

    Le résultat est un dictionnaire où la clé est l'identifiant du volet
    et la valeur est un dictionnaire contenant :
        - name : libellé du volet
        - up, stop, down : identifiants des endpoints correspondants
        - closed : état actuel (si disponible)
    """
    nodes = await client.call("GET", "home/nodes") or []
    result: dict = {}
    for node in nodes:
        # On ne garde que les volets de catégorie "basic_shutter"
        if node.get("category") != "basic_shutter" or node.get("id") is None:
            continue
        endpoints = {e.get("name"): e for e in node.get("show_endpoints") or []}
        # Vérifier que les endpoints essentiels existent
        if not all(name in endpoints for name in ("up", "stop", "down")):
            continue
        result[node["id"]] = {
            "name": node.get("label") or f"Volet {node['id']}",
            "up": endpoints["up"]["id"],
            "stop": endpoints["stop"]["id"],
            "down": endpoints["down"]["id"],
            "closed": endpoints.get("state", {}).get("value"),
        }
    return result

# ---------------------------------------------------------------------------
# Exposition publique
# ---------------------------------------------------------------------------

DOMOTIQUE_FETCHERS = {"shutter": _shutters}

async def shutter_command(client, node_id, endpoint_id):
    """Envoie une commande à un endpoint de volet.

    Les commandes sont de type "void" : aucune valeur à transmettre.
    """
    return await client.call("PUT", f"home/endpoints/{node_id}/{endpoint_id}", {"value": None})
