# Freebox Plus (0.1.0)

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

## Interrupteurs
Un interrupteur est créé par redirection de port, désactivé par défaut.
Activer ceux voulus depuis la page de l'appareil.

## Action générique
```yaml
action: freebox_plus.call_api
data:
  method: GET
  path: fw/redir/
response_variable: reponse
```

## Limites
- Communication en HTTP sur le réseau local (pas de TLS).
- Pas de ré-authentification : si l'accès est révoqué, supprimer puis
  rajouter l'intégration.
