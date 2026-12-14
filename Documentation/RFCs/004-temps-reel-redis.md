# RFC 004 — Temps réel avec WebSocket et Redis Streams

**Statut : acceptée et implémentée.** US couvertes : 18, 19, 20.

## Décision

Les commandes passent en REST. Realtime reçoit ensuite les changements de Core par le stream Redis `discord:events`, puis les diffuse en WebSocket. Le client s'authentifie dans le premier message, s'abonne aux salons et envoie un `ping`.

Après reconnexion, le client renvoie ses abonnements puis un message `resume` avec le dernier identifiant reçu. Realtime rejoue au plus 1 000 événements des salons abonnés. Si le rattrapage est impossible (`resume_failed`), le frontend recharge l'historique REST, ce qu'il fait aussi à chaque reconnexion comme filet de sécurité. La présence est partagée dans Redis, expire après 90 secondes et est diffusée sous forme d'événements `presence.online` et `presence.offline` aux membres des serveurs communs.

## Compromis

- **Gain** : bidirectionnel, compatible avec plusieurs instances Realtime et découplé de Core.
- **Coût** : reconnexion, déduplication et heartbeat gérés par l'application.
- **Limite** : livraison non garantie si Redis tombe ; un événement absent du stream peut seulement être récupéré via l'historique.

## Alternatives

SSE était plus simple pour le flux descendant, mais obligeait à gérer séparément les abonnements et la présence. Redis Pub/Sub perdait l'historique récent.

## Preuves

Décisions : [ADR 006](../ADRs/006-websocket-plutot-que-sse.md) et [ADR 008](../ADRs/008-bus-redis-streams.md). Commits : `7b5f8bd`, `859596e`, `688a5b7`, `3e2cd02`.
