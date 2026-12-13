# RFC 013 — Permissions par salon

**Statut : proposée, non implémentée.** US : 29.

## Proposition

Ajouter sur chaque salon une visibilité (`public`, `private`) et une permission d'écriture (`all_members`, `owner_only`). Une table `channel_members` liste les membres autorisés dans un salon privé.

Core évalue les droits à chaque lecture ou écriture et Realtime appelle Core lors de l'abonnement. Un changement de droits publie `channel.permissions_changed` afin de fermer les abonnements devenus invalides.

## Compromis

- **Gain** : extension minimale du modèle actuel.
- **Coût** : davantage de contrôles et de jointures dans les routes.
- **Limite** : aucun rôle personnalisé ni héritage de permissions n'est prévu.

## Alternative

Des rôles granulaires ressemblant à Discord sont plus flexibles, mais dépassent le besoin et rendent les décisions difficiles à auditer.

## Validation future

Tester salon caché, passage en lecture seule, révocation pendant une connexion WebSocket et refus sans révéler l'existence du salon.
