"""Détection rapide des appels entrants (événement Home Assistant)."""

from __future__ import annotations


def nouveaux_appels(log: list, dernier_id: int | None) -> tuple[list[dict], int | None]:
    """Renvoie les entrées plus récentes que dernier_id et le nouvel id maximal.

    Au premier passage (dernier_id None), rien n'est signalé : on fixe la base.
    """
    ids = [c["id"] for c in log if isinstance(c.get("id"), int)]
    maxi = max(ids, default=dernier_id)
    if dernier_id is None:
        return [], maxi
    neufs = sorted(
        (c for c in log if isinstance(c.get("id"), int) and c["id"] > dernier_id),
        key=lambda c: c["id"],
    )
    return neufs, max(maxi, dernier_id)
