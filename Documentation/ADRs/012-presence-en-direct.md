# ADR 012 — Présence diffusée en direct par le stream, abonnement automatique aux serveurs

**Statut : accepté** le 14/12/2026. Complète l'[ADR 008](008-bus-redis-streams.md).

## Contexte

- La présence (US-19) était lisible par `GET /presence`, mais les clients devaient la redemander régulièrement.
- Realtime ne connaît ni les serveurs ni les membres : Core est la seule source de vérité.
- Un utilisateur peut avoir plusieurs onglets, donc plusieurs connexions : il n'est hors ligne que lorsque la dernière se ferme.

## Décision

- `presence.touch` et `presence.disconnected` renvoient un booléen : « vient de passer en ligne » (aucune connexion valide avant l'écriture) ou « dernière connexion fermée ». Le comptage se fait dans le même pipeline Redis que l'écriture.
- Seuls ces changements d'état publient `presence.online` / `presence.offline` dans le stream `discord:events`, avec l'id du serveur comme `channel_id` et `{"user_id": <id interne>}` dans `data`. Les pings ne publient rien.
- À la connexion WebSocket, Realtime appelle `GET /internal/users/me/servers` (route interne de Core, bloquée par la Gateway) et abonne la socket au canal de chacun de ces serveurs. La liste venant de Core, aucun contrôle supplémentaire n'est nécessaire.
- Le front met à jour la liste des membres à chaque événement et conserve un polling de `/presence` (filet de sécurité).

## Alternatives

- **Polling seul** : aucun changement côté Realtime, mais jusqu'à 30 s de retard et une requête périodique par client.
- **Événement par utilisateur (abonnement à ses amis ou pairs)** : précis, mais demande de recalculer les destinataires à chaque changement.
- **Publier la présence depuis Core** : Core ne voit pas les connexions WebSocket.

## Conséquences

- Les autres membres voient une connexion ou une déconnexion en moins d'une seconde.
- Un rechargement de page produit un `offline` suivi d'un `online` rapprochés : le front peut lisser ce clignotement.
- Un serveur rejoint pendant la session n'est pris en compte qu'à la reconnexion.
- Une connexion qui expire sans fermeture propre ne publie pas `offline` : le polling la rattrape (jusqu'à 90 s plus l'intervalle de polling).
- Évolution possible : un mode « invisible » (non implémenté) consisterait à ne pas appeler `touch` ni publier d'événements pour l'utilisateur concerné. La logique de présence étant isolée dans `presence.py`, ce changement resterait local.