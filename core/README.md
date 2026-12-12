# Core

API métier : utilisateurs, serveurs, membres, salons, invitations et messages. FastAPI + PostgreSQL.

Pour lancer tout le projet, voir le [README à la racine](../README.md).

## Fonctionnement

- Core n'est **pas exposé** : il est appelé par la Gateway, qui a déjà vérifié le jeton Firebase et transmet uniquement son identifiant dans `X-User-Id`.
- Après l'inscription Firebase, le front choisit un nom public avec `GET /usernames/{username}/available`, puis l'enregistre avec `POST /register`. PostgreSQL conserve l'UID Firebase et le nom public, mais ni l'e-mail ni le mot de passe.
- Les migrations SQL de `app/database/migrations/` sont appliquées au démarrage, dans l'ordre, une seule fois chacune.
- Après chaque changement enregistré, un événement est publié dans le stream Redis `discord:events` (`app/event_bus.py`). Si Redis est indisponible, le changement reste enregistré.
- `GET /internal/channels/{id}/access` est appelée par Realtime pour savoir si un utilisateur a accès à un salon. La Gateway bloque `/internal/*`.
- Santé : `/health` (liveness : le processus répond) et `/ready` (readiness : PostgreSQL et Redis répondent en moins d'1 s, sinon 503). Les anciennes routes `/health/live` et `/health/ready` restent disponibles.
- Logs : une ligne JSON par requête avec le `request_id` reçu de la Gateway (`app/observability.py`) ; il est aussi renvoyé dans les erreurs et ajouté aux événements Redis.

Organisation du code : chaque domaine (`communities/`, `messages/`) suit `routes.py` (HTTP) → `service.py` (règles métier, transactions) → `repository.py` (SQL).

## Variables d'environnement

Voir [.env.example](.env.example) : `DATABASE_URL`, `REDIS_URL`, taille du pool, longueur maximale d'un message et taille des pages d'historique.

## Lancer seul (développement)

Avec Python 3.12, un PostgreSQL et un Redis accessibles :

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # puis adapter DATABASE_URL et REDIS_URL
python main.py         # http://127.0.0.1:8000/docs
```

Sans Gateway devant, il faut envoyer soi-même l'en-tête `X-User-Id` pour s'identifier.
