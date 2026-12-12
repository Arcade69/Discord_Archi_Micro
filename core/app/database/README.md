# Structure de la base de données

Ce document décrit le schéma PostgreSQL actuel après l'application de toutes les
migrations de `migrations/`, ainsi que la table de suivi créée par
[connection.py](./connection.py). L'identité d'authentification est gérée par
Firebase : PostgreSQL conserve uniquement l'UID Firebase et le nom public.

## Lecture des tableaux

- **PK** : clé primaire, qui identifie une ligne.
- **FK** : clé étrangère vers une autre table.
- **Non nul** : la colonne ne peut pas contenir `NULL`. Une clé primaire est
  toujours non nulle.
- `uuid` : identifiant unique ; `text` : texte ; `integer` et `bigint` : entiers ;
  `timestamptz` : date et heure avec fuseau horaire.
- `now()` correspond à la date et à l'heure courantes dans PostgreSQL.

## `users` — utilisateurs

| Colonne | Type | Non nul | Description |
|---|---|---|---|
| `id` | `uuid` | Oui | PK ; identifiant interne, généré automatiquement. |
| `firebase_uid` | `text` | Non | Identifiant unique de l'utilisateur dans Firebase Auth. |
| `username` | `text` | Oui | Nom d'utilisateur enregistré par l'application. |
| `created_at` | `timestamptz` | Oui | Date de création du compte, `now()` par défaut. |

`firebase_uid` est unique lorsqu'il est renseigné. L'adresse e-mail, le mot de
passe et les jetons Firebase ne sont pas stockés dans PostgreSQL.

## `servers` — serveurs

| Colonne | Type | Non nul | Description |
|---|---|---|---|
| `id` | `uuid` | Oui | PK ; identifiant généré automatiquement. |
| `name` | `text` | Oui | Nom du serveur, de 1 à 100 caractères. |
| `owner_id` | `uuid` | Oui | FK vers `users.id` ; propriétaire du serveur. |
| `created_at` | `timestamptz` | Oui | Date de création, `now()` par défaut. |

## `server_members` — membres des serveurs

| Colonne | Type | Non nul | Description |
|---|---|---|---|
| `server_id` | `uuid` | Oui | FK vers `servers.id` ; serveur concerné. |
| `user_id` | `uuid` | Oui | FK vers `users.id` ; utilisateur membre. |
| `role` | `text` | Oui | Rôle `owner` ou `member` ; `member` par défaut. |
| `joined_at` | `timestamptz` | Oui | Date d'adhésion, `now()` par défaut. |

La PK est le couple `(server_id, user_id)` : un utilisateur ne peut apparaître
qu'une fois par serveur. La suppression du serveur ou de l'utilisateur supprime
les adhésions associées. Lors de la création d'un serveur par l'application, le
propriétaire est également ajouté comme membre avec le rôle `owner`.

## `channels` — salons

| Colonne | Type | Non nul | Description |
|---|---|---|---|
| `id` | `uuid` | Oui | PK ; identifiant généré automatiquement. |
| `server_id` | `uuid` | Oui | FK vers `servers.id` ; serveur contenant le salon. |
| `name` | `text` | Oui | Nom du salon, de 1 à 100 caractères. |
| `created_at` | `timestamptz` | Oui | Date de création, `now()` par défaut. |

Le couple `(server_id, name)` est unique. La suppression d'un serveur supprime
ses salons.

## `invitations` — invitations aux serveurs

| Colonne | Type | Non nul | Description |
|---|---|---|---|
| `code` | `text` | Oui | PK ; code permettant d'utiliser l'invitation. |
| `server_id` | `uuid` | Oui | FK vers `servers.id` ; serveur à rejoindre. |
| `created_by` | `uuid` | Oui | FK vers `users.id` ; utilisateur ayant créé l'invitation. |
| `expires_at` | `timestamptz` | Non | Date d'expiration ; `NULL` signifie aucune date d'expiration. |
| `max_uses` | `integer` | Non | Nombre maximal d'utilisations ; `NULL` signifie aucune limite. |
| `uses` | `integer` | Oui | Nombre d'utilisations enregistrées, `0` par défaut. |
| `created_at` | `timestamptz` | Oui | Date de création, `now()` par défaut. |

La suppression d'un serveur supprime ses invitations. Un code d'invitation
est sensible : ne le partagez qu'avec les personnes invitées.

## `messages` — messages des salons

| Colonne | Type | Non nul | Description |
|---|---|---|---|
| `id` | `bigint` | Oui | PK ; entier généré automatiquement par PostgreSQL. |
| `channel_id` | `uuid` | Oui | FK vers `channels.id` ; salon contenant le message. |
| `author_id` | `uuid` | Oui | FK vers `users.id` ; auteur du message. |
| `content` | `text` | Oui | Contenu du message. |
| `created_at` | `timestamptz` | Oui | Date de création, `now()` par défaut. |
| `edited_at` | `timestamptz` | Non | Date de la dernière modification ; `NULL` avant modification. |
| `deleted_at` | `timestamptz` | Non | Date de suppression logique ; `NULL` si le message n'est pas marqué supprimé. |

La suppression logique renseigne `deleted_at` sans effacer immédiatement la
ligne ni son contenu. La suppression d'un salon supprime ses messages. Un index
sur `(channel_id, id DESC)` facilite la lecture de l'historique.

## `idempotency_keys` — clés d'idempotence

Cette table permet à l'application de reconnaître une nouvelle tentative de
création d'un message avec la même clé.

| Colonne | Type | Non nul | Description |
|---|---|---|---|
| `user_id` | `uuid` | Oui | FK vers `users.id` ; utilisateur ayant envoyé la requête. |
| `key` | `text` | Oui | Clé d'idempotence fournie pour la requête. |
| `request_hash` | `text` | Oui | Empreinte de la requête, utilisée pour détecter une réutilisation avec d'autres données. |
| `message_id` | `bigint` | Oui | FK vers `messages.id` ; message associé à la requête. |
| `response_json` | `jsonb` | Oui | Copie de la réponse de création, rejeu identiquement même après modification ou suppression du message. |
| `created_at` | `timestamptz` | Oui | Date de création de l'enregistrement, `now()` par défaut. |

La PK est le couple `(user_id, key)`. La suppression de l'utilisateur ou du
message supprime les enregistrements associés. `response_json` est écrite dans
la même transaction que le message afin qu'un rejeu renvoie exactement le
résultat initial, sans publier une deuxième fois l'événement métier.

## `schema_migrations` — suivi des migrations

Cette table est créée par l'application, indépendamment de `0001_init.sql`.
Elle permet de savoir quelles migrations SQL ont déjà été appliquées.

| Colonne | Type | Non nul | Description |
|---|---|---|---|
| `name` | `text` | Oui | PK ; nom du fichier de migration appliqué. |
| `applied_at` | `timestamptz` | Oui | Date d'application, `now()` par défaut. |
