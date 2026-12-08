# ADR 005 — Découpage en 3 services : Gateway, Core, Realtime

**Statut : accepté** le 08/12/2026. Remplace l'[ADR 001](001-structure.md) « backend modulaire à instance unique ».

## Contexte

- Une équipe de 4 personnes (dont 2 sur le front), environ une semaine avant le rendu.
- **Point de départ** : un monolithe FastAPI déjà structuré en couches (`routes` → `service` → `repository`), avec des modules identité, serveurs et salons, messages et temps réel. Il a été extrait en 3 services le 08/12.
- Le cours accepte un monolithe bien structuré, mais demande de justifier le découpage et de montrer comment l'application tient la charge si elle a du succès.
- Deux parties de l'application ne se comportent pas de la même façon : les requêtes REST sont courtes et sans état, alors que le temps réel garde des milliers de connexions WebSocket ouvertes en permanence.

## Options étudiées

- **A. Monolithe modulaire derrière une Gateway.** Le plus rapide et le moins risqué. Mais le WebSocket et la présence restent en mémoire, donc une seule instance possible, et rien à montrer en communication asynchrone.
- **B. 3 services : Gateway, Core, Realtime, reliés par Redis Streams.** On sépare seulement ce qui a une vraie raison de l'être. Le code existant passe presque tel quel dans Core.
- **C. 5 services : Gateway, Users, Guilds & Channels, Messages, Realtime**, chacun avec sa base. Le plus proche de l'image « microservices », mais beaucoup de requêtes SQL à réécrire (jointures entre messages, utilisateurs, salons et membres) et un risque élevé à une semaine du rendu.

## Décision

**Option B.**

- **Realtime est séparé** parce qu'il a un comportement différent : des connexions longues, de l'état en mémoire et une montée en charge à part. Un répartiteur de charge ne choisit l'instance qu'à l'ouverture d'un WebSocket, alors qu'il rééquilibre à chaque requête REST.
- **La Gateway centralise la sécurité** : vérification du jeton Firebase ([ADR 007](007-identite-firebase.md)), limitation des abus, CORS, et blocage des routes internes. Les autres services ne sont pas exposés.
- **Core reste un seul service.** Le découper davantage obligerait Messages à appeler Guilds & Channels à chaque message envoyé pour vérifier l'appartenance : un couplage fort et une panne en cascade, sans gain réel aujourd'hui.
- **Core et Realtime communiquent par Redis Streams** : Core publie un événement après chaque changement, sans connaître Realtime ([ADR 008](008-bus-redis-streams.md)). Realtime n'appelle Core que pour vérifier un droit d'accès au moment d'un abonnement.

Cette démarche, « monolith first », est volontaire : on a d'abord avancé vite sur le métier dans un monolithe bien rangé, puis on a extrait les services là où il y avait une vraie raison de le faire.

## Conséquences

Ce qu'on gagne :

- Realtime peut tourner en plusieurs instances : chacune lit tout le stream Redis, et la présence est partagée dans Redis.
- Une panne de Realtime n'empêche pas d'envoyer ni de lire des messages : seul le direct est perdu, et l'historique reste disponible en REST.
- Core garde ses transactions et ses jointures SQL dans une seule base : pas de cohérence distribuée à gérer ([ADR 003](003-donnees.md)).
- Chaque service a un rôle clair, ce qui permet de répartir le travail.

Ce qu'on accepte :

- Core reste un gros service, et une panne de Core coupe toutes les écritures.
- Redis devient une dépendance : s'il tombe, les messages sont enregistrés mais le temps réel s'arrête jusqu'à son retour.
- Plus de configuration (un Dockerfile par service, docker-compose, healthchecks) et un saut réseau de plus par requête (la Gateway).

## Évolution vers l'option C

On passerait à 5 services si l'équipe grandit, ou si les mesures montrent que les messages saturent Core. Ordre proposé :

1. **Extraire Messages** avec sa propre base. Les droits sur un salon ne se lisent plus par jointure : Messages garde une copie des appartenances, tenue à jour par les événements `member.joined`, `member.left` et `member.kicked` du bus, et une copie du pseudo des auteurs (`user.updated`).
2. Extraire ensuite **Users**, puis **Guilds & Channels**.
3. Supprimer un serveur devient une petite saga : Guilds publie `server.deleted`, et Messages supprime ses messages en réaction.
