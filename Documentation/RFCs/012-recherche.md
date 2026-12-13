# RFC 012 — Recherche de messages

**Statut : proposée, non implémentée.** US : 26.

## Proposition

Commencer avec la recherche plein texte PostgreSQL dans Core : index GIN, langue configurable et filtrage obligatoire par les serveurs auxquels appartient l'utilisateur. Les messages supprimés ne sont pas retournés.

Si la recherche sature PostgreSQL, extraire ensuite un service Search alimenté par le bus Redis Streams.

## Compromis

- **Gain** : aucune copie secondaire ni synchronisation supplémentaire pour le premier stade.
- **Coût** : coût CPU, stockage d'index et contention possible sur la base.
- **Limite** : latence et pertinence non mesurées sur un grand historique.

## Alternative

Un moteur externe comme OpenSearch est plus souple à grande échelle, mais introduit indexation, droits répétés, pannes et réconciliation des suppressions.

## Validation future

Tester un message dans un serveur privé, la suppression, les accents, les mots courts et la pagination stable.
