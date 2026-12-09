# ADR 003 — PostgreSQL pour Core et pagination de l'historique par curseur

**Statut : accepté** le 08/12/2026.

## Contexte

- L'historique des messages grandit sans cesse, et plusieurs personnes écrivent en même temps dans un salon.
- L'appartenance à un serveur (owner, membre), l'unicité d'un membre et l'idempotence de l'envoi de message imposent des règles qui doivent toujours être respectées.
- L'application est découpée en 3 services (voir l'[ADR 005](005-decoupage-3-services.md)) : seul Core a besoin d'une base de données. Realtime n'a pas de base, et Redis ne sert qu'au bus d'événements et à la présence.

## Décision

- **Une base PostgreSQL, propriété de Core**, seul service à la lire et l'écrire. Elle contient `users`, `servers`, `server_members`, `channels`, `invitations`, `messages` et `idempotency_keys`, avec des contraintes (clés étrangères, unicité) et des transactions.
- **Migrations SQL versionnées** dans `core/app/database/migrations/`, appliquées automatiquement au démarrage de Core, une seule fois chacune et dans l'ordre.
- **Messages identifiés par un entier croissant** (`bigint` généré). L'historique est indexé par `(channel_id, id DESC)` et paginé par **curseur opaque** (l'id du dernier message vu, encodé) : chaque page renvoie au plus 50 messages et le curseur de la page suivante.
- **Envoi idempotent** : chaque envoi porte un en-tête `Idempotency-Key`. La clé et l'empreinte de la requête sont enregistrées avec le message, dans la même transaction : une même clé renvoie le message déjà créé, et une même clé avec un autre contenu renvoie 409.
- **Suppression douce** : un message supprimé garde sa ligne avec une date `deleted_at` et n'apparaît plus dans l'historique. Une modification remplit `edited_at`.
- Toutes les lectures se font sur la base principale, pour qu'un utilisateur voie toujours ce qu'il vient d'écrire.

## Alternatives

- **Pagination par offset** (`LIMIT … OFFSET …`) : simple, mais les pages se décalent quand de nouveaux messages arrivent, et le coût augmente avec la profondeur.
- **Curseur sur `(created_at, id)`** : utile si l'id n'était pas croissant. Ici l'id suffit et l'index est plus petit.
- **Une base par service** (option C de l'ADR 005) : isolation complète, mais il faudrait remplacer les jointures entre messages, utilisateurs et membres par des copies tenues à jour par des événements. Prévu dans l'évolution de l'ADR 005.
- **Base distribuée ou NoSQL** (par exemple Cassandra pour les messages) : capacité supérieure, mais complexité prématurée sans mesures.
- **Réplique de lecture** : décharge la base principale, mais peut renvoyer des données en retard.

## Conséquences

- Un index accélère la lecture de l'historique au prix d'écritures et de stockage en plus. Le curseur ne permet pas de sauter directement à une page précise.
- La base est un point de panne unique : il faut des sauvegardes, une procédure de restauration et des objectifs de perte et de reprise (RPO, RTO). Les données sont dans un volume Docker persistant.
- Les messages supprimés restent en base : il faudra une purge si le volume devient important.
- Mesurer avant d'ajouter une réplique ou de partitionner la table des messages (par salon ou par date).
