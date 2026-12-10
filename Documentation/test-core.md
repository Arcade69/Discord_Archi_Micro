# Tester le Core et les écritures PostgreSQL

Les lanceurs `scripts/test_core.sh` et `scripts/test_core.cmd` exécutent le script Python `scripts/test_core.py` directement dans le conteneur Core. Il n'est donc pas nécessaire d'obtenir un jeton Firebase et la Gateway n'est pas contournée en production : cette exécution est réservée au diagnostic local. Le fichier `.cmd` évite de modifier la politique d'exécution PowerShell de Windows.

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
bash scripts/test_core.sh
```

Pour conserver les données après le test et les inspecter manuellement :

```bash
KEEP_TEST_DATA=1 bash scripts/test_core.sh
```

Depuis Windows PowerShell :

```powershell
.\scripts\test_core.cmd
```

```powershell
$env:KEEP_TEST_DATA = "1"
.\scripts\test_core.cmd
```

Le script affiche `OK` à la fin si toutes les vérifications passent. En cas d'erreur, le statut de fin et la requête ou le contrôle SQL concerné sont affichés.

## Ce qui est vérifié

Le test simule un propriétaire, un membre et un utilisateur extérieur grâce aux en-têtes normalement ajoutés par la Gateway. Il vérifie :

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
- toutes les opérations actuellement déclarées dans `/openapi.json`.

Après chaque écriture, le script interroge PostgreSQL avec `asyncpg` et contrôle directement les tables `users`, `servers`, `server_members`, `channels`, `invitations`, `messages` et `idempotency_keys`.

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
