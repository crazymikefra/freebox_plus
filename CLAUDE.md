# Freebox Plus

Intégration personnalisée Home Assistant (domaine `freebox_plus`) pour l'API
Freebox OS, complémentaire de l'intégration officielle `freebox`.
Box cible : Freebox Delta. Dépôt public sur GitHub, installé via HACS
(dépôt personnalisé).
Besoin de départ : activer et désactiver des redirections de ports depuis HA.

Échanger et commenter en français.

## Architecture (`custom_components/freebox_plus/`)
- `api.py` : client (appairage, session HMAC-SHA1, HTTPS avec repli HTTP).
- `modules.py` : lectures (`FETCHERS`) et commandes (`SWITCHES`), sans import HA.
- `monitoring.py` : capteurs en lecture seule (`SENSORS`), sans import HA.
- `reseau.py`, `button.py` : pause par profil et Wake-on-LAN.
- `confort.py`, `number.py` : luminosité et accès Wi-Fi invité.
- `groupes.py` : répartition en sous-appareils ; y inscrire tout nouveau module.
- `medias.py`, `select.py`, `media_player.py` : téléchargements, TV et Player.
- `domotique.py`, `cover.py` : volets RTS ; ne jamais conserver `props` (codes radio).
- `officiel.py`, `device_tracker.py` : reprise de fonctions de l'intégration officielle.
- `extra.py`, `actions.py` : mise à jour, DynDNS, coupure Wi-Fi et accès invité.
- `__init__.py` : coordinateur (30 s) et action `freebox_plus.call_api`.
- `switch.py`, `sensor.py`, `config_flow.py` : couche Home Assistant.

Pour ajouter un module : une fonction de lecture renvoyant `{id: objet}`,
l'inscrire dans `FETCHERS`, puis dans `SWITCHES` s'il se commande.

## Tests
`python3 -B tests/test_offline.py` (fausse box, sans dépendance).
La couche Home Assistant n'a pas de test automatisé.

## État au 08/12/2026 (version 0.4.0)
Validé sur la Delta :
appairage, liste des redirections, baux DHCP, état de connexion,
puissance optique, bascule d'une redirection (vérifiée dans Freebox OS),
liaison en HTTPS (`liaison_box: https`), ré-authentification, sous-appareils,
pause Internet par profil (dans les deux sens, liste des appareils intacte).

À tester :
- interrupteurs DMZ, Wi-Fi, serveur VPN et VM ;
- commandes des services, Wake-on-LAN, luminosité, mode des téléchargements ;
- volets RTS (commande `void` envoyée avec `{"value": null}`, non vérifié).

Player : celui de l'installation (POP) n'expose pas l'API de commande
(`api_available: false`, sans `id`) ; `media_player.py` n'est pas testé en réel.

Release GitHub : à créer quand la version sera stable.

## Documentation API
- Copie locale de la doc de la box : `docs/dev/Freebox OS.pdf` (hors Git).
- En ligne, ancienne (v2/v4) : https://dev.freebox.fr/sdk/os/
- Plus récente, hébergée par la box : http://mafreebox.freebox.fr/doc/index.html
- Chemins de commande (redirections, DMZ, Wi-Fi, VPN, VM) conformes à la
  documentation de la box (vérifié le 08/12/2026).

## Précautions
- Les interrupteurs restent désactivés par défaut.
- Ne jamais exposer ni journaliser la configuration Wi-Fi (elle contient la
  clé), ni `app_token` ou `session_token`.
- Si HA tourne dans une VM de la Freebox, ne pas éteindre cette VM.
- Sur la vraie box, demander avant toute écriture (POST, PUT, DELETE).
