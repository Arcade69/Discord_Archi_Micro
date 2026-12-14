# RFC du projet

Une RFC décrit une solution proposée ou déjà livrée. Elle explique le problème, le choix, ses compromis et ses limites. Une RFC **proposée** ne signifie pas que la fonctionnalité existe dans le code.

## Architecture livrée

| RFC | Sujet | Statut |
|---|---|---|
| [002](002-architecture-trois-services.md) | Gateway, Core et Realtime | Acceptée, implémentée |
| [003](003-identite-firebase.md) | Identité Firebase et jeton Bearer | Acceptée, implémentée |
| [004](004-temps-reel-redis.md) | WebSocket, Redis Streams et rattrapage | Acceptée, implémentée |
| [005](005-persistance-exploitation.md) | PostgreSQL, idempotence et Docker Compose | Acceptée, implémentée |
| [009](009-indicateur-saisie.md) | Indicateur de saisie (WebSocket, éphémère) | Acceptée, implémentée |

## Fonctionnalités non implémentées

| RFC | Sujet | US | Statut |
|---|---|---|---|
| [006](006-amis-messages-prives.md) | Amis et messages privés | 28, 36 | Proposée |
| [007](007-moderation.md) | Modération et signalements | 22, 23 | Proposée |
| [008](008-reactions.md) | Réactions emoji | 15 | Proposée |
| [010](010-notifications-non-lus.md) | Notifications et non-lus | 24, 25 | Proposée |
| [011](011-pieces-jointes.md) | Pièces jointes | 16, 17 | Proposée |
| [012](012-recherche.md) | Recherche | 26 | Proposée |
| [013](013-permissions-salon.md) | Permissions par salon | 29 | Proposée |
| [014](014-montee-en-charge.md) | Montée en charge | 30 | Proposée |
| [015](015-disponibilite-pannes.md) | Disponibilité et pannes | 31 | Proposée |

La [RFC 001](../Archives/rfc-messagerie.md) reste archivée : ses propositions sont remplacées par les décisions finales ci-dessus.
