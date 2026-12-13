# RFC 002 — Architecture en trois services

**Statut : acceptée et implémentée.** US couvertes : architecture générale.

## Décision

Le frontend appelle uniquement la **Gateway**. Celle-ci vérifie l'identité puis route vers **Core** pour le métier ou **Realtime** pour le WebSocket. Core possède PostgreSQL ; Redis Streams découple Core de Realtime.

## Pourquoi

Les requêtes REST sont courtes, tandis que le temps réel maintient des connexions longues. Séparer Realtime permet de le multiplier sans imposer plusieurs instances à Core. Core reste groupé pour conserver des transactions et des jointures simples.

## Compromis

- **Gain** : sécurité centralisée, responsabilités claires et Realtime extensible.
- **Coût** : un saut réseau, davantage de configuration et plusieurs pannes possibles.
- **Limite** : Core reste un point de panne et un futur goulot d'étranglement.

## Alternatives

Un monolithe aurait été plus simple. Cinq services auraient donné plus d'indépendance, mais exigeaient de dupliquer les appartenances et de gérer une cohérence distribuée.

## Preuves

Décision : [ADR 005](../ADRs/005-decoupage-3-services.md). Commits principaux : `92f20d3`, `829d43e`, `6dbec9a`.
