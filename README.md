# Freebox Plus (0.1.0)

Freebox API integration for home assistant

## Installation
1. Copier `custom_components/freebox_plus` dans `/config/custom_components/`.
2. Redémarrer Home Assistant.
3. Paramètres > Appareils et services > Ajouter une intégration > Freebox Plus.
4. Valider la demande sur l'écran du Freebox Server.
5. Dans Freebox OS : Paramètres > Gestion des accès > Applications,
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
