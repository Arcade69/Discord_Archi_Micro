# RFC 014 — Montée en charge

**Statut : proposée, non implémentée.** US : 30.

## Hypothèse

Valider d'abord avec 100 000 connexions actives et 1 000 messages par seconde. Ces valeurs sont des objectifs de test, pas une capacité mesurée.

## Proposition

Multiplier Gateway et Core derrière un répartiteur HTTP, puis Realtime derrière un répartiteur de WebSockets. Core reste sans session locale. Les instances Realtime lisent toutes Redis Streams et la présence reste dans Redis. Ajouter un pool PostgreSQL, des limites de connexion et des métriques par composant.

Avant de découper davantage, mesurer le premier goulot d'étranglement. Extraire Messages avec sa propre base seulement si Core sature.

## Compromis

- **Gain** : mise à l'échelle progressive et indépendante de Realtime.
- **Coût** : fan-out Redis multiplié, journaux plus volumineux et exploitation d'un répartiteur.
- **Limite** : le fan-out actuel à chaque instance ne convient pas indéfiniment.

## Alternatives

Répliquer tout immédiatement en cinq services créerait de la cohérence distribuée avant toute mesure. Redis Cluster ou Kafka sont réservés au moment où Redis Streams et sa rétention sont dépassés.
