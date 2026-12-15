# Discord_Archi_Micro

Application de messagerie communautaire en texte, inspirée de Discord : on crée des serveurs, on y invite des personnes, on discute dans des salons, et les messages arrivent en temps réel.

Projet du cours *Architecture microservices* (back-end) et *Cloud Front* (front-end).

## Sommaire

- [Architecture](#architecture)
- [Prérequis](#prérequis)
- [Configuration](#configuration)
- [Lancement](#lancement)
- [Vérifier que tout marche](#vérifier-que-tout-marche)
- [Commandes utiles](#commandes-utiles)
- [API](#api)
- [Structure du dépôt](#structure-du-dépôt)
- [Documentation](#documentation)

## Architecture

```mermaid
flowchart LR
  U[Navigateur] -->|pages| F[Front<br/>React + nginx]
  U -.->|inscription, connexion| FB[Firebase Auth]
  U -->|REST + WebSocket<br/>jeton Firebase| G[Gateway]
  G -->|REST + X-User-Id| C[Core]
  G -->|WebSocket, /presence| R[Realtime]
  C --> PG[(PostgreSQL)]
  C -->|XADD événements| RS[(Redis)]
  RS -->|XREAD| R
  R -->|présence| RS
  R -->|droits d'accès à un salon| C
```

| Service | Rôle |
|---|---|
| **Gateway** | Seul point d'entrée de l'API. Vérifie le jeton Firebase, gère le CORS, limite le nombre de requêtes (rate limiting), transmet uniquement l'identifiant vérifié aux services (`X-User-Id`) et bloque les routes internes. |
| **Core** | Utilisateurs, serveurs, membres, salons, invitations et messages. Seul service relié à PostgreSQL. Publie un événement dans Redis après chaque changement. |
| **Realtime** | Connexions WebSocket, abonnements aux salons, présence en ligne et indicateur « en train d'écrire ». Lit les événements dans Redis et les pousse aux abonnés. Peut tourner en plusieurs instances. |
| **PostgreSQL** | Données de Core. |
| **Redis** | Stream d'événements `discord:events` et présence partagée entre les instances de Realtime. |
| **Front** | Application React compilée par Vite et servie par nginx. |

L'inscription et la connexion sont déléguées à **Firebase Auth** : PostgreSQL ne stocke ni mot de passe ni adresse e-mail. L'utilisateur choisit ensuite un nom public enregistré dans Core. Les choix d'architecture sont expliqués dans les [ADR](Documentation/ADRs/). Le schéma détaillé et le trajet d'un message sont dans [Documentation/architecture.md](Documentation/architecture.md).

## Prérequis

- **Docker** et **Docker Compose v2** (`docker compose version` doit répondre).
- Un **projet Firebase** avec la connexion par **e-mail / mot de passe** activée (console Firebase > Authentication > Sign-in method).
- Les ports **8000** et **5173** libres sur la machine.

## Configuration

Copier le fichier d'exemple à la racine du projet, puis le remplir :

```bash
cp .env.example .env
```

| Variable | Obligatoire | Description |
|---|---|---|
| `POSTGRES_PASSWORD` | oui | Mot de passe de la base, choisi librement. Uniquement des lettres et des chiffres, car il est placé dans une URL. Il n'est appliqué qu'à la création de la base. |
| `VITE_FIREBASE_API_KEY` | oui | Configuration web Firebase. |
| `VITE_FIREBASE_AUTH_DOMAIN` | oui | Configuration web Firebase. |
| `VITE_FIREBASE_PROJECT_ID` | oui | Configuration web Firebase. Sert aussi à la Gateway pour vérifier les jetons. |
| `VITE_FIREBASE_STORAGE_BUCKET` | oui | Configuration web Firebase. |
| `VITE_FIREBASE_MESSAGING_SENDER_ID` | oui | Configuration web Firebase. |
| `VITE_FIREBASE_APP_ID` | oui | Configuration web Firebase. |
| `VITE_API_URL` | non | Adresse de la Gateway vue par le navigateur, intégrée au build du front (REST et WebSocket). Par défaut `http://localhost:8000`. |
| `ALLOWED_ORIGINS` | non | Origines du front autorisées par la Gateway (CORS et WebSocket), séparées par des virgules. Par défaut `http://localhost:5173`. |
| `LOG_LEVEL` | non | Niveau de logs de Core, Realtime et la Gateway. Par défaut `INFO`. |

**Où trouver les valeurs Firebase** : console Firebase > ⚙️ Paramètres du projet > onglet *Général* > *Vos applications* > application web > *Configuration du SDK* (bloc `firebaseConfig`). Chaque champ correspond à une variable : `apiKey` → `VITE_FIREBASE_API_KEY`, `projectId` → `VITE_FIREBASE_PROJECT_ID`, etc.

Ces valeurs ne sont pas secrètes : elles finissent dans le code envoyé au navigateur. Le fichier `.env` n'est quand même jamais versionné. Aucune clé de compte de service n'est nécessaire.

## Lancement

```bash
docker compose up --build
```

Le premier lancement prend quelques minutes. Les services démarrent dans l'ordre grâce à leurs healthchecks : PostgreSQL et Redis, puis Core (qui crée les tables), Realtime, la Gateway et enfin le front.

| URL | Contenu |
|---|---|
| http://localhost:5173 | Application (front) |
| http://localhost:8000/health | Liveness de la Gateway (le processus répond) |
| http://localhost:8000/ready | Readiness de la Gateway (Core et Realtime joignables, sinon 503) |
| ws://localhost:8000/ws | WebSocket temps réel |

Core, Realtime, PostgreSQL et Redis ne sont pas accessibles depuis la machine : seuls la Gateway et le front exposent un port.

## Vérifier que tout marche

1. Tous les conteneurs doivent être `healthy` (le front affiche simplement `Up`) :
   ```bash
   docker compose ps
   ```
2. La Gateway répond, et refuse une requête sans jeton :
   ```bash
   curl http://localhost:8000/health    # {"status":"ok"}
   curl http://localhost:8000/ready     # {"status":"ok","checks":{"core":"ok","realtime":"ok"}}
   curl -i http://localhost:8000/servers # 401
   ```
3. Ouvrir http://localhost:5173, créer un compte, puis se connecter.
4. Pour le temps réel, ouvrir l'application dans deux navigateurs avec deux comptes, rejoindre le même salon et envoyer un message : il apparaît chez l'autre sans recharger la page.
5. Pour tester toutes les routes du Core et vérifier directement leurs écritures dans PostgreSQL :
   ```bash
   # Linux / WSL / macOS
   bash scripts/test_core.sh
   ```
   ```powershell
   # Windows PowerShell
   .\scripts\test_core.cmd
   ```
   Le détail du scénario et les requêtes SQL de diagnostic sont dans [Documentation/test-core.md](Documentation/test-core.md).
6. Pour lancer tous les tests du backend (Core, puis Gateway et Realtime), comme le fait la CI :
   ```bash
   # Linux / WSL / macOS
   bash scripts/test_backend.sh
   ```
   ```powershell
   # Windows PowerShell
   .\scripts\test_backend.cmd
   ```

## Commandes utiles

```bash
docker compose up --build -d     # lancer en arrière-plan
docker compose logs -f gateway   # suivre les logs d'un service (core, realtime, gateway…)
docker compose down              # arrêter (les données sont conservées)
docker compose down -v           # arrêter ET effacer la base et Redis (repart de zéro)
docker compose exec postgres psql -U discord -d discord -c '\dt'   # voir les tables
```

Pour développer le front sans Docker : voir [frontend/README.md](frontend/README.md).

## API

Toutes les routes passent par la Gateway (`http://localhost:8000`) avec l'en-tête `Authorization: Bearer <jeton Firebase>`. La documentation interactive de Core n'est pas exposée publiquement.

| Méthode | Route | Rôle |
|---|---|---|
| GET | `/usernames/{username}/available` | Vérifier qu'un nom public est disponible (seule route sans jeton) |
| POST | `/register` | Enregistrer le nom public associé à l'identité Firebase |
| GET | `/me` | Mon profil (403 tant que `/register` n'a pas été effectué) |
| PATCH | `/me/username` | Changer mon nom public |
| GET | `/servers` | Mes serveurs |
| POST | `/servers` | Créer un serveur (avec un salon `general`) |
| PATCH / DELETE | `/servers/{id}` | Renommer / supprimer un serveur (propriétaire) |
| POST | `/servers/{id}/leave` | Quitter un serveur (pas pour le propriétaire) |
| GET / POST | `/servers/{id}/channels` | Lister / créer des salons (créer : propriétaire seulement) |
| PATCH / DELETE | `/servers/{id}/channels/{channelId}` | Renommer / supprimer un salon (propriétaire) |
| GET | `/servers/{id}/members` | Membres du serveur |
| DELETE | `/servers/{id}/members/{userId}` | Exclure un membre (propriétaire) |
| PATCH | `/servers/{id}/members/{userId}` | Changer le rôle d'un membre, `owner` ou `member` (propriétaire) |
| POST | `/servers/{id}/invitations` | Créer un code d'invitation (propriétaire) |
| POST | `/invitations/join` | Rejoindre un serveur avec un code |
| GET | `/channels/{id}/messages` | Historique paginé, du plus récent au plus ancien (`?cursor=` pour la page suivante, `?limit=` jusqu'à 50) |
| POST | `/channels/{id}/messages` | Envoyer un message (en-tête `Idempotency-Key` obligatoire) |
| PATCH | `/messages/{id}` | Modifier son message |
| DELETE | `/messages/{id}` | Supprimer son message |
| GET | `/presence?user_ids=a,b` | Parmi ces utilisateurs, ceux qui sont en ligne |

Les erreurs ont toujours la même forme : `{"error": {"code": "...", "message": "...", "request_id": "..."}}`.

**Limitation du débit** : la Gateway accepte 100 requêtes par minute et par adresse IP, avec des limites plus basses pour créer un serveur (10/min), un salon (30/min), envoyer un message (60/min), rejoindre un serveur (20/min), renommer (10/min) ou supprimer (5/min) un serveur. Au-delà, elle répond `429`.

**WebSocket** (`/ws`) : un navigateur ne peut pas ajouter d'en-tête à un WebSocket, donc le premier message envoyé doit être `{"type": "auth", "token": "<jeton Firebase>"}`, dans les 10 secondes. La Gateway répond `{"type": "authenticated"}`, et la connexion est automatiquement abonnée aux serveurs de l'utilisateur (pour la présence).

Messages que le client envoie :

| Message | Effet |
|---|---|
| `{"type": "subscribe", "channel_id": "..."}` | Recevoir les événements d'un salon (Realtime vérifie les droits auprès de Core). Réponse : `subscribed`. |
| `{"type": "ping"}` | Garder la connexion et la présence, au moins toutes les 60 secondes. Réponse : `pong`. |
| `{"type": "typing", "channel_id": "..."}` | Prévenir les autres abonnés du salon que l'on écrit (2 secondes au moins entre deux envois). |
| `{"type": "resume", "last_id": "..."}` | Après une reconnexion, recevoir les événements manqués depuis le dernier id reçu. Réponse : `resumed`, ou `resume_failed` s'il faut recharger l'historique en REST. |

Événements envoyés par le serveur, au format `{"v": 1, "id": "<id dans le stream Redis>", "type": "...", "data": {...}}` :

- messages : `message.created`, `message.updated`, `message.deleted` ;
- saisie : `typing` ;
- présence : `presence.online`, `presence.offline` ;
- serveurs, salons et membres : `server.created`, `server.updated`, `server.deleted`, `channel.created`, `channel.updated`, `channel.deleted`, `member.joined`, `member.left`, `member.kicked`.

Codes de fermeture : `4401` (pas authentifié ou inscription non terminée), `4403` (origine non autorisée), `4408` (aucun message depuis 60 secondes), `1001` ou `1013` (service arrêté ou indisponible : le front se reconnecte).

## Structure du dépôt

```
.
├── docker-compose.yml   lance tous les services
├── .env.example         variables à copier dans .env
├── gateway/             point d'entrée : jeton Firebase, CORS, routage HTTP et WebSocket
├── core/                API métier (FastAPI + PostgreSQL)
│   └── app/
│       ├── auth/            identité transmise par la Gateway, route /me
│       ├── communities/     serveurs, membres, salons, invitations
│       ├── messages/        messages, pagination, idempotence
│       ├── internal/        routes appelées par les autres services
│       ├── database/        connexion et migrations SQL (appliquées au démarrage)
│       └── event_bus.py     publication des événements dans Redis
├── realtime/            WebSocket, abonnements, présence, saisie, lecture du stream Redis
├── frontend/            application React (Vite), servie par nginx
├── scripts/             scripts de test (test_core, test_backend) pour Linux et Windows
├── tests/backend/       tests de la Gateway et de Realtime
├── .github/workflows/   CI : lint du front et du back, build Docker, tests d'intégration
└── Documentation/       documents de conception
```

## Documentation

- [Architecture](Documentation/architecture.md) : schéma détaillé des services et trajet d'un message
- [User stories](Documentation/user-stories.md) : ce qui est codé et ce qui est seulement conçu
- [RFC](Documentation/RFCs/) : décisions finales et propositions non implémentées
- [ADR](Documentation/ADRs/) : décisions d'architecture
- [Plan d'implémentation](Documentation/implementation-plan.md)
