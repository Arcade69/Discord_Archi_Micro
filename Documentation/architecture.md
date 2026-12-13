# Architecture

Ce document complète la section [Architecture du README](../README.md#architecture) avec deux schémas : la vue d'ensemble des services, puis le trajet d'un message de l'envoi jusqu'à sa diffusion. Les choix qui les expliquent sont dans les [ADR](ADRs/), surtout l'[ADR 005](ADRs/005-decoupage-3-services.md) (découpage en 3 services), l'[ADR 007](ADRs/007-identite-firebase.md) (jeton Firebase vérifié par la Gateway) et l'[ADR 008](ADRs/008-bus-redis-streams.md) (Redis Streams comme bus d'événements).

## Vue d'ensemble

```mermaid
flowchart LR
    user(["Navigateur"])
    firebase["Firebase Auth<br/>(Google)"]

    subgraph docker["Réseau Docker (docker compose)"]
        front["Front React<br/>nginx · port 5173<br/>(Vite en dev)"]
        gateway["Gateway FastAPI<br/>port 8000<br/>vérifie le jeton Firebase<br/>CORS · X-Request-ID"]
        core["Core FastAPI<br/>API REST<br/>serveurs, salons, messages"]
        realtime["Realtime FastAPI<br/>WebSocket · présence"]
        postgres[("PostgreSQL")]
        redis[("Redis<br/>stream discord:events<br/>+ présence")]
    end

    user -- "HTTP : pages statiques" --> front
    user -- "connexion → jeton (ID token)" --> firebase
    user -- "HTTP REST + Bearer jeton" --> gateway
    user <-- "WebSocket /ws<br/>1er message = jeton" --> gateway
    gateway -. "clés publiques Google<br/>(vérif. signature)" .-> firebase

    gateway -- "HTTP + X-User-* + X-Request-ID" --> core
    gateway -- "HTTP /presence" --> realtime
    gateway <-- "WebSocket relayé" --> realtime

    core -- "SQL" --> postgres
    core -- "XADD événements" --> redis
    redis -- "XREAD (chaque instance)" --> realtime
    realtime -- "présence (sorted sets)" --> redis
    realtime -- "HTTP /me, droits d'accès au salon" --> core

    classDef ext fill:#fff4e5,stroke:#e8a33d
    class firebase ext
```

- Seuls la Gateway (port 8000) et le front (port 5173) sont accessibles depuis la machine. Core, Realtime, PostgreSQL et Redis restent sur le réseau interne de Docker.
- Le navigateur ne parle jamais directement à Core ni à Realtime : le REST comme le WebSocket passent par la Gateway, qui vérifie le jeton Firebase et transmet l'identité vérifiée (`X-User-Id`) avec un `X-Request-ID`.
- Core est le seul service relié à PostgreSQL. Après chaque changement, il publie un événement dans le stream Redis `discord:events`, que chaque instance de Realtime lit pour le pousser aux clients abonnés.
- Chaque service expose `/health` et `/ready`, utilisés par les healthchecks de `docker-compose.yml`.

## Envoyer un message

```mermaid
sequenceDiagram
    autonumber
    actor A as Utilisateur A
    participant G as Gateway
    participant C as Core
    participant P as PostgreSQL
    participant R as Redis
    participant RT as Realtime
    actor B as Utilisateur B (même salon)

    Note over A,B: Avant : A et B ont ouvert le WebSocket /ws via la Gateway<br/>et envoyé {type: "subscribe", channel_id} (droits vérifiés par Core)

    A->>G: POST /channels/{id}/messages<br/>Bearer jeton Firebase + Idempotency-Key
    G->>G: vérifie le jeton, crée le X-Request-ID
    G->>C: POST /channels/{id}/messages<br/>X-User-Id + X-Request-ID
    C->>P: membre du serveur du salon ?
    C->>P: transaction : INSERT message + clé d'idempotence
    C->>R: XADD discord:events<br/>type "message.created" + request_id
    C-->>G: 201 Created (le message)
    G-->>A: 201 Created

    RT->>R: XREAD (en attente sur le stream)
    R-->>RT: événement message.created
    RT-->>A: WebSocket {type: "message.created", data}
    RT-->>B: WebSocket {type: "message.created", data}
    Note over RT,B: Realtime pousse à tous les abonnés du salon,<br/>y compris A. Le WebSocket passe par la Gateway (relais).
```

1. A envoie son message en HTTP à la Gateway, qui vérifie son jeton Firebase et ajoute un `X-Request-ID`.
2. Core vérifie que A est membre du serveur, enregistre le message dans PostgreSQL dans une transaction, puis publie `message.created` dans le stream Redis et répond 201. Avec la même `Idempotency-Key`, un renvoi ne crée pas de doublon : Core répond 200 avec le message d'origine.
3. Realtime lit l'événement dans le stream et le pousse en WebSocket à tous les abonnés du salon. Les droits ont été vérifiés une fois, au moment de l'abonnement.
