# RFC 006 — Amis et messages privés

**Statut : proposée, non implémentée.** US : 28 et 36.

## Proposition

Ajouter `friend_requests` avec une contrainte unique sur les deux utilisateurs, puis une relation d'amitié symétrique après acceptation. Une conversation privée est créée avec exactement deux participants et un identifiant canonique, afin qu'une paire ne produise qu'une conversation.

Core contrôle que l'émetteur connaît le destinataire par un serveur partagé ou une amitié. Realtime utilise des événements `friend.requested` et `direct_message.created`, sans les diffuser aux salons publics.

## Compromis

- **Gain** : modèle compréhensible, réutilisation de la pagination des messages.
- **Coût** : nouvelles règles de confidentialité, d'acceptation et de blocage utilisateur.
- **Limite** : les utilisateurs bloqués et les demandes de disparition volontaire restent à définir.

## Alternative

Garder les messages privés comme salons ordinaires simplifie le stockage, mais étend mal les droits d'accès et les listes de conversations.

## Validation future

Vérifier les doublons concurrents, les demandes croisées, le refus silencieux et l'accès interdit à une troisième personne.
