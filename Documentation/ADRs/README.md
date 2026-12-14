# Décisions d'architecture (ADR)

Un fichier par décision. Une décision acceptée n'est jamais réécrite : si elle change, on ajoute un nouvel ADR qui la remplace, et l'ancien passe au statut « remplacé ». On garde ainsi l'histoire des choix et leurs raisons.

| ADR | Décision | Statut |
|---|---|---|
| [001](001-structure.md) | Backend modulaire à instance unique | Remplacé par 005 |
| [002](002-identite.md) | Identité OIDC et session serveur par cookie | Remplacé par 007 |
| [003](003-donnees.md) | PostgreSQL pour Core et pagination de l'historique par curseur | Accepté |
| [004](004-temps-reel.md) | WebSocket et présence sur une seule instance | Remplacé par 006 et 008 |
| [005](005-decoupage-3-services.md) | Découpage en 3 services : Gateway, Core, Realtime | Accepté |
| [006](006-websocket-plutot-que-sse.md) | WebSocket plutôt que SSE pour le temps réel | Accepté |
| [007](007-identite-firebase.md) | Identité Firebase, jeton vérifié par la Gateway | Accepté |
| [008](008-bus-redis-streams.md) | Redis Streams comme bus d'événements, et présence dans Redis | Accepté |
| [009](009-health-duplique-par-service.md) | `health.py` copié dans chaque service plutôt qu'une bibliothèque partagée | Accepté |
| [010](010-logs-json-request-id.md) | Logs JSON et `request_id` propagé entre services, `observability.py` copié dans chaque service | Accepté |
| [011](011-contrat-http-erreurs.md) | Contrat REST, codes HTTP et format uniforme des erreurs | Accepté |
| [012](012-presence-en-direct.md) | Présence diffusée en direct par le stream, abonnement automatique aux serveurs | Accepté |

Chaque ADR suit le même plan : **Contexte**, **Options étudiées** (ou Alternatives, ou Alternatives rejetées), **Décision**, **Conséquences**.
