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
- **Envoi idempotent** : chaque création de message exige un en-tête `Idempotency-Key` de 1 à 128 caractères ASCII visibles, sans espace. La clé est propre à l'utilisateur ; deux utilisateurs peuvent donc employer la même valeur.
- **Empreinte et réponse initiale** : l'empreinte couvre le salon et le contenu normalisé. La clé, l'empreinte, le message et une copie JSON de la réponse initiale sont enregistrés dans la même transaction. Un rejeu identique répond en 200 avec cette réponse initiale, même si le message a depuis été modifié ou supprimé. La première création répond en 201.
- **Conflit de clé** : une clé déjà enregistrée pour une requête différente — autre salon ou autre contenu — répond en 409 avec le code `idempotency_conflict`.
- **Concurrence** : un verrou advisory transactionnel PostgreSQL sérialise les créations portant le même couple utilisateur/clé. Une seule requête crée le message et publie `message.created` ; les autres rejouent le résultat avec 200.
- **Rétention** : les clés ne sont pas expirées dans le MVP. Elles sont conservées avec leur message puis supprimées lors de la suppression effective en cascade du message ou de l'utilisateur ; une politique de purge pourra être ajoutée après mesure du volume.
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
- Les clés d'idempotence augmentent le stockage avec une empreinte et une copie compacte de la réponse. Leur conservation garantit un rejeu stable pendant toute la durée de vie du message.
- Le verrou PostgreSQL protège les créations concurrentes sans ajouter un service de coordination distinct. Le client doit conserver la même clé lorsqu'il retente exactement le même envoi, et en générer une nouvelle si le contenu change.
- Mesurer avant d'ajouter une réplique ou de partitionner la table des messages (par salon ou par date).
