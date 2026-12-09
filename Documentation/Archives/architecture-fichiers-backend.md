# Architecture proposée des fichiers du backend

**Statut : proposition à discuter, non implémentée.** Cette arborescence est un guide pour organiser le MVP défini dans [l'architecture du projet](./architecture.md), la [RFC](./rfc-messagerie.md) et le [plan d'implémentation](./implementation.md). Elle ne crée aucun fichier de code et ne garantit pas que les noms définitifs seront conservés.

Le backend actuel contient un `main.py` minimal, un `requirements.txt` vide, un `README.md`, un `.gitignore` et le dossier `Documentation`. Les autres fichiers de code ci-dessous sont **à créer** si l'équipe adopte cette organisation. Aucun framework Python, ORM ou outil de migration n'a encore été choisi ; les noms restent indépendants de ces choix.

## Arborescence cible du MVP

```text
backend/
├── .gitignore                       # Existant : exclusions Git à compléter si nécessaire
├── README.md                        # Existant : à compléter avec les procédures vérifiées
├── requirements.txt                 # Existant : dépendances Python, actuellement vide
├── .env.example                     # À créer : noms des variables et exemples sans secrets
├── main.py                          # Existant : à adapter en point d'entrée de l'application
├── Documentation/                   # Documents existants, y compris ce fichier
│   ├── architecture.md
│   ├── architecture-fichiers-backend.md
│   ├── implementation.md
│   ├── rfc-messagerie.md
│   ├── esquisse de la bdd discord.docx
│   └── adr/
│       ├── README.md
│       ├── 001-structure.md
│       ├── 002-identite.md
│       ├── 003-donnees.md
│       └── 004-temps-reel.md
├── app/
│   ├── __init__.py
│   ├── application.py               # Construction de l'application et cycle de vie
│   ├── config.py                    # Configuration et validation au démarrage
│   ├── errors.py                    # Erreurs métier et format de réponse commun
│   ├── observability.py             # Logs structurés, identifiants de requête, métriques
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py            # Connexions, transactions et arrêt du pool
│   │   └── migrations/
│   │       └── ...                  # Migrations versionnées selon l'outil choisi
│   ├── auth/
│   │   ├── __init__.py
│   │   ├── routes.py                # Connexion, retour OIDC, déconnexion et /me
│   │   ├── oidc.py                  # Flux OIDC, validation et communication fournisseur
│   │   ├── sessions.py              # Création, validation et révocation des sessions
│   │   ├── security.py              # Cookie, CSRF, Origin et protections communes
│   │   └── repository.py            # Persistance des utilisateurs et sessions
│   ├── communities/
│   │   ├── __init__.py
│   │   ├── routes.py                # Serveurs, invitations et salons : interface HTTP
│   │   ├── schemas.py               # Validation et formats des entrées/sorties
│   │   ├── service.py               # Création serveur, adhésion, invitations et salons
│   │   ├── permissions.py           # Règles d'appartenance et rôle propriétaire
│   │   └── repository.py            # Accès aux serveurs, membres, salons et invitations
│   ├── messages/
│   │   ├── __init__.py
│   │   ├── routes.py                # Historique et création/modification/suppression
│   │   ├── schemas.py               # Validation et représentations des messages
│   │   ├── service.py               # Règles métier, transactions et publication post-commit
│   │   ├── pagination.py            # Encodage et validation des curseurs
│   │   ├── idempotency.py           # Clés, empreintes et rejouement de réponse
│   │   └── repository.py            # Requêtes de messages et d'idempotence
│   ├── realtime/
│   │   ├── __init__.py
│   │   ├── websocket.py             # Connexion, authentification et abonnements
│   │   ├── events.py                # Formats versionnés et diffusion autorisée
│   │   └── presence.py              # Connexions actives, heartbeat et état en mémoire
│   └── health/
│       ├── __init__.py
│       └── routes.py                # Liveness et readiness réservées à l'exploitation
├── contracts/
│   ├── openapi.yaml                 # Contrat HTTP versionné à rédiger
│   └── websocket.md                 # Messages, événements et erreurs WS à rédiger
└── tests/
    ├── conftest.py                  # Fixtures et configuration de test partagées
    ├── unit/
    │   ├── test_permissions.py
    │   ├── test_pagination.py
    │   └── test_validation.py
    ├── integration/
    │   ├── test_auth.py
    │   ├── test_communities.py
    │   ├── test_messages.py
    │   ├── test_realtime.py
    │   └── test_health.py
    └── e2e/
        └── test_chat_flow.py        # Parcours complet à travers les interfaces du backend
```

Les fichiers `__init__.py` identifient les packages Python. Les dossiers de tests et de migrations seront organisés selon les outils finalement retenus ; `conftest.py` suppose par exemple le choix de pytest. Les ellipses désignent des fichiers de migration à produire, pas un fichier littéral.

## Rôle des ensembles de fichiers

| Ensemble | Responsabilité | Limite à respecter |
|---|---|---|
| `main.py` et `app/application.py` | Démarrer l'application, enregistrer les routes, initialiser les dépendances et gérer l'arrêt propre. | Ne pas y placer les règles métier ni les secrets. |
| `app/config.py` | Lire et valider la configuration : base, fournisseur OIDC, URL autorisées, durée de session et paramètres d'exploitation. | Échouer explicitement si une configuration indispensable est absente ; `.env.example` ne contient que des valeurs fictives. |
| `app/errors.py` et `app/observability.py` | Format d'erreur commun, identifiant de requête, logs et métriques. | Ne jamais enregistrer de secrets, de liens d'invitation ou de contenu de message. |
| `app/database/` | Connexions, transactions et migrations versionnées PostgreSQL. | Les contraintes, index et migrations font partie du livrable ; prévoir sauvegarde et restauration. |
| `app/auth/` | Connexion OIDC, compte interne, session, CSRF et vérification d'Origin. | Le fournisseur gère les mots de passe ; l'identité utilisée par le métier vient de la session, pas du client. |
| `app/communities/` | Serveurs, membres, invitations, salons et règles de droits. | Un propriétaire est aussi membre ; contrôler l'appartenance à chaque accès, y compris en temps réel. |
| `app/messages/` | Messages, historique par curseur et création idempotente. | Vérifier les droits dans la transaction ; diffuser uniquement après un commit réussi. |
| `app/realtime/` | WebSocket, diffusion et présence par utilisateur. | Authentifier la connexion, vérifier l'Origin et les droits, fermer à expiration ou révocation ; l'état local ne convient qu'à une instance. |
| `app/health/` | Routes de santé et vérification des dépendances nécessaires. | Restreindre l'accès au réseau d'exploitation et ne pas exposer de détails sensibles. |
| `contracts/` et `tests/` | Décrire les interfaces et vérifier règles métier, intégration et parcours. | Garder les contrats synchronisés avec le code et tester aussi les refus et pannes. |

Les fichiers `routes.py` traduisent HTTP vers les services ; les fichiers `schemas.py` définissent les formes et validations d'entrée/sortie ; les `service.py` coordonnent les opérations métier ; les `repository.py` isolent les requêtes de persistance. Les transactions sont coordonnées par les services avec `database/connection.py`, pas décidées indépendamment par chaque requête.

## Parcours entre fichiers

1. **Connexion :** `auth/routes.py` démarre le flux avec `oidc.py`, vérifie le retour, puis `sessions.py` et `repository.py` créent ou retrouvent l'utilisateur et la session. `security.py` applique les protections du cookie et du CSRF.
2. **Création d'un serveur :** `communities/routes.py` valide l'entrée, puis `service.py` crée le serveur et son adhésion propriétaire dans une transaction via `repository.py`.
3. **Envoi d'un message :** `messages/routes.py` transmet identité, contenu et clé d'idempotence à `service.py` ; les droits sont vérifiés avec `permissions.py`, le message et le résultat idempotent sont enregistrés atomiquement, puis `realtime/events.py` diffuse après commit.
4. **Historique :** `messages/routes.py` vérifie la demande ; le service contrôle l'accès et utilise `pagination.py` et `repository.py` pour lire une page ordonnée sur le primaire.
5. **Temps réel :** `websocket.py` valide session et Origin, puis les abonnements ; `events.py` vérifie les droits à la distribution et `presence.py` compte les connexions. Les événements peuvent être perdus : la reconnexion recharge l'historique récent comme décrit dans la RFC.

## Ordre suggéré de création

1. **Fondations :** compléter `main.py`, `application.py`, `config.py`, gestion des erreurs, observabilité, connexion et migrations.
2. **Identité :** créer `auth/`, les tests associés et la configuration du fournisseur.
3. **Communautés :** créer `communities/`, ses contraintes et ses tests.
4. **Messages :** créer `messages/`, l'index d'historique, l'idempotence et leurs tests.
5. **Temps réel :** créer `realtime/`, puis vérifier authentification, diffusion, présence et reconnexion.
6. **Contrats et livraison :** maintenir `contracts/` en parallèle, compléter tests, README et procédures de démarrage et d'exploitation après vérification.

Les fonctionnalités futures (permissions par salon, recherche, pièces jointes, notifications, messages directs, réactions et reprise fiable) ne sont pas représentées comme fichiers du MVP. Leur découpage sera défini lors de leur conception détaillée ; un déploiement multi-instance nécessitera notamment une coordination de présence et une diffusion partagées.
