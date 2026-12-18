# Freebox Plus (0.5.0)

Intégration Home Assistant non officielle pour l'API Freebox OS : redirections
de ports, Wi-Fi, VPN, contrôle parental, volets Somfy RTS et bien d'autres
réglages. Développée et essayée sur une **Freebox Delta** ; certaines fonctions
dépendent du modèle de box.

Elle complète l'intégration officielle `freebox`, sans la remplacer, et peut
cohabiter avec elle. Certaines entités font alors doublon (présence,
températures, appels, Wi-Fi, redémarrage).

## Installation

### Avec HACS
1. HACS > rechercher **Freebox Plus**.
2. Télécharger, puis redémarrer Home Assistant.

Si l'intégration n'apparaît pas encore dans la liste de HACS : menu ⋮ >
Dépôts personnalisés, ajouter `https://github.com/crazymikefra/freebox_plus`,
type **Intégration**.

### Manuelle
Copier `custom_components/freebox_plus` dans `/config/custom_components/`,
puis redémarrer Home Assistant.

Après chaque mise à jour, un redémarrage de Home Assistant est nécessaire.

## Configuration
1. Paramètres > Appareils et services > Ajouter une intégration > Freebox Plus.
2. Valider la demande sur l'écran du Freebox Server.
3. Dans Freebox OS : Paramètres > Gestion des accès > Applications, donner à
   « Home Assistant Freebox Plus » les droits voulus.

| Droit (selon les libellés de Freebox OS) | Nécessaire pour |
|---|---|
| Modification des réglages de la Freebox | la plupart des commandes |
| Profils / contrôle parental | pause Internet par profil |
| Journal d'appels | appels manqués, messagerie vocale |
| Téléchargements | mode des téléchargements |
| Enregistrements TV | programmations |
| Maison connectée | volets |
| Contrôle des VM | machines virtuelles |

Une fonction sans le droit requis, ou absente de la box, est indisponible sans
bloquer le reste. Le journal indique « Module … indisponible ».

Si l'accès est révoqué sur la box, Home Assistant propose de reconfigurer
l'intégration. Il faut ensuite redonner les droits dans Freebox OS.

## Entités

Elles sont réparties en sous-appareils de « Freebox Plus ». Les noms suivent
ceux donnés sur la box.

| Sous-appareil | Contenu |
|---|---|
| Freebox Plus | état de la connexion, débits instantanés, puissance optique (dBm) |
| Pare-feu | un interrupteur par redirection de ports, DMZ |
| Wi-Fi | un interrupteur par réseau et par radio, Wi-Fi général, planification, WPS, accès invités actifs, durée de coupure temporaire |
| VPN | un interrupteur par serveur VPN |
| Services | FTP, UPnP IGD et AV, partages Windows et Mac, AirMedia, téléchargements et leur mode, enregistrements TV, appels manqués, messagerie vocale, DynDNS |
| Réseau local | « Pause Internet » par profil, ports Ethernet et SFP, Freeplug, baux DHCP statiques |
| Wake-on-LAN | un bouton « Réveiller » par appareil connu |
| Boîtier | températures, ventilateur, disques, écran, veille, bandeau LED, mise à jour, redémarrage, machines virtuelles |
| Domotique | volets Somfy RTS (monter, stop, descendre) |
| Player | lecteur multimédia, si le Player propose l'API de commande |
| Présence | un capteur « connecté / déconnecté » par appareil connu du réseau |

Un appareil sans nom principal sur la box prend un autre nom détecté par
celle-ci, sinon son fabricant suivi de la fin de l'adresse MAC, sinon
l'adresse MAC. Quand plusieurs appareils portent le même nom, la fin de leur
adresse MAC est ajoutée.

Les capteurs de présence ne sont pas des « traqueurs » : ils ne servent pas
directement à suivre la position d'une personne. La mise à jour depuis une
version qui créait des traqueurs les retire, avec les appareils en trop.

### Activation par défaut
- **Actifs :** capteurs, volets, Player.
- **Désactivés :** interrupteurs, boutons, curseurs de luminosité, mode des
  téléchargements et capteurs de présence.

Pour en activer plusieurs : Paramètres > Appareils et services > Entités,
filtrer sur Freebox Plus, sélectionner puis « Activer ».

## Actions

Toutes sont réservées aux administrateurs (et aux automatisations).

Couper le Wi-Fi pour une durée :
```yaml
action: freebox_plus.disable_wifi
data:
  minutes: 30
```

Créer un accès Wi-Fi invité temporaire. Le mot de passe est renvoyé dans la
réponse ; par défaut, un seul appareil et Internet uniquement :
```yaml
action: freebox_plus.create_guest_access
data:
  description: Ami de passage
  hours: 4
response_variable: invite
```

Appeler directement l'API :
```yaml
action: freebox_plus.call_api
data:
  method: GET
  path: fw/redir/
response_variable: reponse
```

## Appels

**Option : afficher le dernier appelant manqué.** Désactivée par défaut, car le
nom et le numéro seraient visibles de tous les utilisateurs et conservés dans
l'historique. Pour l'activer : Paramètres > Appareils et services > Freebox Plus
> Configurer. Le capteur « Appels manqués » gagne alors les attributs
`last_name` et `last_number`. L'événement `freebox_plus_call` (ci-dessous)
porte toujours l'appelant, sans option.

L'intégration interroge le journal d'appels toutes les 5 s et déclenche
l'événement `freebox_plus_call` à chaque nouvelle entrée, appels sortants
compris. Pour un appel entrant, l'événement part dès la sonnerie.

Données : `id`, `type`, `number`, `name`, `datetime`, `duration`. Le champ
`type` vaut `missed` (appel entrant, y compris pendant la sonnerie),
`accepted` (appel entrant décroché) ou `outgoing` (appel sortant).

Exemple pour ne réagir qu'aux appels entrants :
```yaml
triggers:
  - trigger: event
    event_type: freebox_plus_call
conditions:
  - condition: template
    value_template: "{{ trigger.event.data.type != 'outgoing' }}"
```
Dans le message, `{{ trigger.event.data.name }}` donne le nom ou le numéro.

## Précautions
- Les méthodes autres que `GET` de `call_api` modifient la box.
- Les réponses de `call_api` peuvent contenir des secrets (clés Wi-Fi, codes
  radio des volets, mots de passe de caméras) : ne pas les publier.
- Certains attributs contiennent des données personnelles : adresses IP et MAC.
  Vérifier avant de partager une capture.
- Si Home Assistant tourne dans une VM de la Freebox, ne pas éteindre cette VM.
- DMZ, Wi-Fi général, redémarrage, planifications et pause Internet peuvent
  couper l'accès au réseau : les essayer depuis une machine câblée.
- Les volets RTS ne renvoient pas leur position : l'état affiché est indicatif.

## État des essais

Essayé en réel sur une Freebox Delta : appairage et ré-authentification,
HTTPS, redirections de ports, pause Internet par profil, sous-appareils, la
plupart des capteurs de connexion et de réseau, présence, appels entrants,
volets RTS, accès Wi-Fi invité, coupure temporaire du Wi-Fi, interrupteurs
Wi-Fi (général, WPS et radios), services (AirMedia et autres), serveur VPN,
Wake-on-LAN, luminosité, mode des téléchargements et messagerie vocale.

Pas essayé en réel :
- la DMZ (aucune adresse configurée sur la box de test) ;
- les machines virtuelles (la box de test n'a pas de disque dur) ;
- le lecteur multimédia : le Player POP ne propose pas l'API.

## Développement

Tests sans dépendance, avec une fausse box et un faux Home Assistant :
```bash
python3 -B -m unittest discover -s tests
```

## Limites
- HTTPS avec les certificats racine de Free, avec repli sur HTTP s'il échoue
  (voir l'attribut `liaison_box` du capteur de connexion).
- L'alarme, les caméras et les détecteurs ne sont pas gérés.
- Les opérations destructrices (formatage, suppressions, réinitialisation du
  Wi-Fi, utilisateurs VPN, extinction) ne sont volontairement pas proposées.

## Licence
[MIT](LICENSE)
