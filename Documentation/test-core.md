# Tester le backend

Les lanceurs `scripts/test_backend.sh` et `scripts/test_backend.cmd` exécutent les suites Core, Gateway et Realtime dans leurs conteneurs respectifs. Le fichier `.cmd` évite de modifier la politique d'exécution PowerShell de Windows.

Les lanceurs `scripts/test_core.sh` et `scripts/test_core.cmd` restent disponibles pour n'exécuter que le scénario Core.

## Prérequis

Démarrer l'application :

```powershell
docker compose up --build -d
docker compose ps
```

PostgreSQL, Redis et Core doivent être `healthy`. PowerShell, Docker et Docker Compose sont suffisants ; aucune bibliothèque Python supplémentaire n'est à installer sur la machine.

## Exécution

Depuis la racine du projet avec Linux, macOS ou WSL :

```bash
bash scripts/test_backend.sh
```

Pour conserver les données après le test et les inspecter manuellement :

```bash
KEEP_TEST_DATA=1 bash scripts/test_backend.sh
```

Depuis Windows PowerShell :

```powershell
.\scripts\test_backend.cmd
```

```powershell
$env:KEEP_TEST_DATA = "1"
.\scripts\test_backend.cmd
```

Les scripts affichent `OK` à la fin si toutes les vérifications passent. En cas d'erreur, le statut de fin et la requête, la connexion ou le contrôle SQL concerné sont affichés.

## Ce qui est vérifié

La suite Core simule un propriétaire, un membre et un utilisateur extérieur grâce aux en-têtes normalement ajoutés par la Gateway. Elle vérifie notamment :

- les deux sondes de santé ;
- le refus d'une route sans identité ;
- le refus de `GET /me` avant la fin de l'inscription ;
- la disponibilité puis l'enregistrement des noms publics avec `GET /usernames/{username}/available` et `POST /register` ;
- l'absence de toute colonne `email` dans `users` ;
- la création d'un serveur et de son salon `general` ;
- la liste des serveurs et des salons ;
- la création d'un salon et le refus pour un non-membre ;
- la création et la consommation d'une invitation ;
- l'ajout du membre et son accès interne au salon ;
- le refus d'accès au salon pour un utilisateur extérieur ;
- la création d'un message et le rejeu idempotent ;
- la lecture de l'historique, la modification et la suppression logique ;
- les conflits d'inscription, les pseudos dupliqués, les salons dupliqués et les contraintes des invitations ;
- la pagination, les curseurs invalides et l'autorisation de modifier ou supprimer un message ;
- toutes les opérations actuellement déclarées dans `/openapi.json`.

La suite Gateway vérifie l'authentification, les routes publiques et internes, le filtrage des faux en-têtes d'identité, CORS, la normalisation des erreurs amont, le routage vers Realtime et le relais WebSocket.

La suite Realtime vérifie les sondes, la présence dans Redis, l'authentification WebSocket, le ping, les abonnements acceptés ou refusés, la diffusion Redis vers les clients et le nettoyage des abonnements.

Après chaque écriture, le script interroge PostgreSQL avec `asyncpg` et contrôle directement les tables `users`, `servers`, `server_members`, `channels`, `invitations`, `messages` et `idempotency_keys`.

Les suites Gateway et Realtime utilisent des doubles contrôlés uniquement pour isoler les erreurs amont. Le stockage de présence et la consommation du stream d'événements restent couverts par Redis ou par le code de distribution réel.

## Effets sur les données

Par défaut, le script écrit temporairement dans la base avec des identifiants uniques, puis supprime les serveurs et utilisateurs de test dans un bloc de nettoyage. C'est la raison pour laquelle `SELECT` exécuté après une exécution normale retourne zéro ligne.

Avec `KEEP_TEST_DATA=1`, les données sont conservées uniquement si tout le scénario réussit. Le script affiche alors le préfixe exact à utiliser dans les requêtes.

Si le processus est interrompu brutalement, il est possible d'identifier les données restantes :

```powershell
docker compose exec postgres psql -U discord -d discord -c "SELECT id, firebase_uid, username FROM users WHERE firebase_uid LIKE 'core-test-%';"
```

Le script peut être relancé sans réutiliser les données précédentes.

## Vérification manuelle

Pour observer les données pendant ou après un test manuel :

```powershell
docker compose exec postgres psql -U discord -d discord -c "\dt"
docker compose exec postgres psql -U discord -d discord -c "SELECT id, name, owner_id FROM servers ORDER BY created_at DESC LIMIT 10;"
docker compose exec postgres psql -U discord -d discord -c "SELECT id, channel_id, author_id, content, edited_at, deleted_at FROM messages ORDER BY id DESC LIMIT 10;"
docker compose exec postgres psql -U discord -d discord -c "SELECT user_id, key, message_id, created_at FROM idempotency_keys ORDER BY created_at DESC LIMIT 10;"
docker compose exec postgres psql -U discord -d discord -c "SELECT id, firebase_uid, username FROM users WHERE firebase_uid LIKE 'core-test-%' ORDER BY created_at DESC;"
```

Une ligne récente avec `edited_at` renseigne que le `PATCH` a été enregistré. Une ligne avec `deleted_at` renseigne que le `DELETE` du Core a bien effectué une suppression logique ; cette ligne ne doit plus être retournée par l'historique des messages.

Pour supprimer ensuite les données conservées :

```bash
docker compose exec -T postgres psql -U discord -d discord -v ON_ERROR_STOP=1 -c \
  "BEGIN;
   DELETE FROM servers
   WHERE owner_id IN (SELECT id FROM users WHERE firebase_uid LIKE 'core-test-%');
   DELETE FROM users WHERE firebase_uid LIKE 'core-test-%';
   COMMIT;"
```
