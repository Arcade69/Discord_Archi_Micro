# ADR 006 — WebSocket plutôt que SSE pour le temps réel

**Statut : accepté** le 08/12/2026, précisé le 14/12/2026 (message `resume`, reconnexion, `typing`). Remplace, avec l'[ADR 008](008-bus-redis-streams.md), l'[ADR 004](004-temps-reel.md).

## Contexte

- Les messages doivent apparaître sans recharger la page (US-18), la présence doit être visible (US-19), et l'application doit rattraper ce qui a été manqué après une coupure (US-20).
- Les actions (envoyer, modifier, supprimer un message) passent de toute façon par l'API REST : le canal temps réel sert surtout à recevoir.
- Le temps réel est porté par un service à part, Realtime, derrière la Gateway ([ADR 005](005-decoupage-3-services.md)), et l'identité est un jeton Firebase ([ADR 007](007-identite-firebase.md)).
- Le code existant (monolithe du 08/12) avait déjà un WebSocket fonctionnel : abonnement par salon, `ping`, contrôle des droits. Une première version des user stories prévoyait plutôt SSE.

## Options étudiées

- **SSE (Server-Sent Events)** : flux HTTP du serveur vers le client, simple, avec reconnexion automatique et en-tête `Last-Event-ID` gérés par le navigateur.
- **WebSocket** : connexion bidirectionnelle permanente.
- **Polling** : le client redemande régulièrement les nouveautés.

## Décision

**WebSocket.**

- **Déjà codé et testé** : le WebSocket existait dans le monolithe et a été déplacé tel quel dans Realtime. Passer à SSE aurait demandé de réécrire le service à quelques jours du rendu.
- **Bidirectionnel** : le client envoie lui-même `subscribe` pour choisir ses salons et `ping` pour prouver qu'il est encore là, ce qui renouvelle sa présence. Avec SSE, chaque abonnement et chaque battement de cœur auraient été des requêtes REST séparées.
- **Authentification simple** : ni `EventSource` (SSE) ni le WebSocket du navigateur ne permettent d'envoyer un en-tête `Authorization`. Avec SSE, il aurait fallu un ticket court en plus, demandé en REST puis passé dans l'URL. Avec le WebSocket, le premier message envoyé est `{"type": "auth", "token": "<jeton Firebase>"}`, vérifié par la Gateway : le jeton n'apparaît jamais dans une URL ni dans les logs.
- **Vu en cours** (jour 2 : « commandes en REST, événements en WebSocket »), ce qui le rend plus simple à défendre et à expliquer.

Protocole retenu : `auth`, puis `subscribe` (avec `channel_id`), `ping` au moins toutes les 60 secondes, `resume` (avec `last_id`) après une reconnexion et `typing` (avec `channel_id`). Le serveur envoie des événements `{"v": 1, "id": "...", "type": "message.created", "data": {...}}` ; `id` vaut `null` pour les événements éphémères (`typing`).

## Conséquences

- Il faut gérer nous-mêmes ce que SSE offrait gratuitement : la reconnexion côté front (attente croissante de 1 s à 30 s, sans réessai pour les codes 4401 et 4403) et le rattrapage. Après une reconnexion, le client renvoie son dernier `id` reçu dans un message `resume` (envoyé après les `subscribe`) ; si le rejeu est impossible, Realtime répond `resume_failed` et le front recharge l'historique en REST (US-20).
- Les connexions sont longues : un répartiteur de charge ne choisit l'instance qu'à l'ouverture, et un redémarrage provoque une vague de reconnexions. Le délai de reconnexion croît de façon exponentielle ; un aléa (jitter) reste à ajouter pour étaler la vague.
- La Gateway doit relayer un WebSocket, et pas seulement du HTTP : elle recopie les messages dans les deux sens entre le client et Realtime.
- Un `ping` régulier est obligatoire : sans message pendant 60 secondes, la connexion est fermée (code 4408).