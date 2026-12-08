# Freebox Plus (0.4.0)

Freebox API integration for home assistant

## Installation

### Avec HACS (dépôt public uniquement)
HACS ne gère pas les dépôts privés.

1. HACS > menu ⋮ > Dépôts personnalisés.
2. Ajouter `https://github.com/crazymikefra/freebox_plus`, type **Intégration**.
3. Télécharger **Freebox Plus**, puis redémarrer Home Assistant.

### Manuelle
Copier `custom_components/freebox_plus` dans `/config/custom_components/`,
puis redémarrer Home Assistant.

## Configuration
1. Paramètres > Appareils et services > Ajouter une intégration > Freebox Plus.
2. Valider la demande sur l'écran du Freebox Server.
3. Dans Freebox OS : Paramètres > Gestion des accès > Applications,
   donner à « Home Assistant Freebox Plus » le droit
   « Modification des réglages de la Freebox ».

## Entités
Elles sont réparties en sous-appareils de « Freebox Plus » : Pare-feu, Wi-Fi,
VPN, Services, Réseau local, Wake-on-LAN, Boîtier, Player et Domotique. Les noms suivent ceux
donnés sur la box.

Les interrupteurs sont désactivés par défaut : activer ceux voulus depuis
la page de l'appareil.

| Module | Entité |
|---|---|
| Redirections de ports | un interrupteur par règle |
| DMZ | un interrupteur |
| Wi-Fi | un interrupteur par réseau et par radio |
| Serveur VPN | un interrupteur par serveur |
| Machines virtuelles | démarrage / arrêt propre |
| Services | FTP, UPnP IGD, UPnP AV, partages Windows et Mac, AirMedia |
| Disques | température et espace libre par partition |
| Ports Ethernet et SFP | état du lien |
| Téléchargements | nombre de tâches actives et débits |
| Freeplug | état de chaque boîtier |
| Profils | « Pause Internet » par profil (blocage jusqu'à désactivation) |
| Wake-on-LAN | un bouton par appareil connu (désactivé par défaut) |
| Planifications et écran | Wi-Fi, veille, bandeau LED, WPS, masquage à l'écran (selon le modèle) |
| Luminosité | écran et bandeau LED (curseurs) |
| Wi-Fi invité | nombre d'accès actifs, sans les clés |
| Téléchargements (mode) | planification, normal, réduit ou pause |
| Enregistrements TV | capteur des programmations (lecture seule) |
| Freebox Player | lecteur multimédia : lecture, pistes, volume |
| Volets Somfy RTS | monter, stop, descendre (état indicatif) |
| Système | températures, ventilateur, débits instantanés |
| Appels | appels manqués, bouton « marquer comme lus » |
| Présence | un traqueur par appareil du réseau |
| Box | Wi-Fi général et redémarrage (désactivés par défaut) |
| Mise à jour et DynDNS | état (lecture seule) |
| Actions | `disable_wifi` (coupure temporaire), `create_guest_access` (invité) |
| DHCP | capteur listant les baux statiques |
| Connexion | capteur d'état (IP, plage de ports en attribut) |
| Fibre | puissance optique reçue et émise (dBm) |

Les machines virtuelles demandent en plus le droit de contrôle des VM.

**Attention :** si Home Assistant tourne dans une VM de la Freebox, ne pas
activer l'interrupteur de cette VM : l'éteindre couperait Home Assistant.

## Action générique
```yaml
action: freebox_plus.call_api
data:
  method: GET
  path: fw/redir/
response_variable: reponse
```

## Limites
- HTTPS avec les certificats racine de Free, avec repli sur HTTP s'il échoue
  (voir l'attribut `liaison_box` du capteur de connexion).
- Si l'accès est révoqué sur la box, Home Assistant propose de le
  reconfigurer ; redonner ensuite les droits dans Freebox OS.
