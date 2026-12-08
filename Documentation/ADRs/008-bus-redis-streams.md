# ADR 008 — Redis Streams comme bus d'événements, et présence dans Redis

**Statut : accepté** le 08/12/2026. Remplace, avec l'[ADR 006](006-websocket-plutot-que-sse.md), l'[ADR 004](004-temps-reel.md).

## Contexte

- Core enregistre les changements (messages créés, modifiés, supprimés…) et Realtime doit les pousser aux clients connectés ([ADR 005](005-decoupage-3-services.md)). Core ne doit pas dépendre de Realtime.
- Si l'application a du succès, il faudra plusieurs instances de Realtime : un utilisateur peut être connecté à n'importe laquelle, et la présence doit être la même partout.
- Les connexions peuvent être coupées : il faut pouvoir rattraper les événements manqués (US-20).

## Décision

- **Redis Streams comme bus.** Après chaque changement enregistré en base, Core ajoute un événement au stream `discord:events` (`XADD`), en gardant environ les 10 000 derniers. Chaque événement contient `channel_id`, `type` et `data`.
- **Si Redis est indisponible, le changement reste enregistré** : Core écrit un avertissement dans ses logs, et seul le direct est perdu. Le client retrouve le message en rechargeant l'historique.
- **Chaque instance de Realtime lit tout le stream** avec `XREAD`, sans consumer group : comme un abonné peut être connecté à n'importe quelle instance, chacune doit voir tous les événements. Elle part du dernier événement existant au démarrage, puis suit l'id du dernier lu, ce qui lui permet de reprendre sans trou après une erreur passagère.
- **Chaque événement envoyé au client porte l'id de son entrée dans le stream**, pour le rattrapage après une coupure : le client renverra le dernier id reçu en se réabonnant, et Realtime relira le stream à partir de là.
- **Droits** : à l'abonnement à un salon, Realtime demande à Core si l'utilisateur y a accès (`GET /internal/channels/{id}/access`). Core reste la seule source de vérité. La Gateway bloque `/internal/*`.
- **Présence dans Redis**, partagée entre les instances : pour chaque utilisateur, une entrée par connexion, valable 90 secondes et renouvelée par chaque message du client (`ping` au moins toutes les 60 secondes). Un utilisateur est en ligne s'il a au moins une connexion valable. Si une instance plante, ses connexions expirent seules.
- Redis est lancé avec `appendonly` pour que le stream et la présence survivent à un redémarrage.

## Alternatives

- **Appel HTTP direct de Core vers Realtime** (utilisé brièvement pendant le découpage) : couplage fort, Core doit connaître toutes les instances de Realtime, et un événement est perdu si Realtime ne répond pas.
- **Redis Pub/Sub** : plus simple, mais sans historique : impossible de rattraper après une coupure, et un événement est perdu si personne n'écoute à ce moment-là.
- **Kafka, RabbitMQ ou NATS** : plus de garanties et d'outils, mais un composant de plus à installer et à exploiter. Redis était déjà nécessaire pour la présence.
- **Consumer group partagé** : chaque événement n'irait qu'à une seule instance de Realtime, alors que les abonnés sont répartis sur toutes. Il conviendrait en revanche à un futur service (Notifications, Search) qui traite chaque événement une seule fois.
- **Présence en mémoire** (version du monolithe) : simple, mais fausse dès qu'il y a deux instances.

## Conséquences

- Core ne connaît pas Realtime : on peut ajouter d'autres services qui lisent le bus (notifications, recherche) sans toucher à Core.
- Plusieurs instances de Realtime peuvent tourner derrière la Gateway (US-30), ce qui a été testé avec deux instances.
- La livraison vers un client connecté est « au plus une fois » : si sa connexion tombe, il doit rattraper avec le dernier id reçu, ou recharger l'historique si cet id n'est plus dans le stream.
- La présence peut rester « en ligne » jusqu'à 90 secondes après une coupure brutale.
- Un membre exclu reste abonné jusqu'à ce que Realtime traite l'événement `member.kicked` (prévu à l'étape 9 du [plan d'implémentation](../implementation-plan.md)).
- Redis devient une dépendance du temps réel et de la présence : sa panne n'empêche pas d'écrire, mais coupe le direct.
