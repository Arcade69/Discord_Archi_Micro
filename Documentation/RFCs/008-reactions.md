# RFC 008 — Réactions emoji

**Statut : proposée, non implémentée.** US : 15.

## Proposition

Créer `message_reactions(message_id, user_id, emoji)` avec une clé primaire composée. Un appel répété est idempotent : l'ajout par l'utilisateur existe déjà ou est supprimé selon l'opération demandée. Core publie `reaction.added` ou `reaction.removed` après transaction.

Le frontend reçoit les compteurs agrégés, et non une liste complète d'utilisateurs, à l'affichage initial.

## Compromis

- **Gain** : unicité garantie par PostgreSQL et événements légers.
- **Coût** : davantage d'écritures et d'événements sur les messages populaires.
- **Limite** : liste d'emoji, taille maximale et politique de surcharge restent à fixer.

## Alternative

Stocker les réactions dans un champ JSON permet une lecture unique, mais rend les écritures concurrentes et les contraintes d'unicité difficiles.

## Validation future

Tester deux ajouts concurrents du même utilisateur, le retrait idempotent et l'interdiction sur un salon inaccessible.
