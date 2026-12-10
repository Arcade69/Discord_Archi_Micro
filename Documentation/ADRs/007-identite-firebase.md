# ADR 007 — Identité déléguée à Firebase, jeton vérifié par la Gateway

**Statut : accepté** le 08/12/2026. Remplace l'[ADR 002](002-identite.md) « identité déléguée et session serveur » (OIDC et cookie de session).

## Contexte

- Inscription et connexion sont indispensables. Gérer nous-mêmes les mots de passe, leur stockage et leur récupération ajoute des risques sans valeur pour le projet.
- Le front utilisait déjà **Firebase Auth** (inscription par e-mail et mot de passe, connexion, réinitialisation), alors que le back attendait un fournisseur OIDC avec un cookie de session : les deux ne pouvaient pas communiquer.
- L'application est découpée en plusieurs services (voir l'[ADR 005](005-decoupage-3-services.md)) : il faut un seul endroit qui vérifie l'identité.
- Le navigateur doit aussi s'authentifier sur un WebSocket, auquel il ne peut pas ajouter d'en-tête `Authorization` (voir l'[ADR 006](006-websocket-plutot-que-sse.md)).

## Décision

- **Firebase Auth gère l'identité.** Le front connecte l'utilisateur et récupère un jeton d'identité Firebase (`getIdToken()`), qu'il envoie à chaque requête : `Authorization: Bearer <jeton>`.
- **La Gateway vérifie le jeton** avec `firebase-admin` : signature, émetteur, audience (l'identifiant du projet Firebase) et expiration. Sinon, elle répond 401 et la requête n'atteint aucun service. Seul l'identifiant du projet est nécessaire : aucune clé secrète n'est stockée.
- **La Gateway transmet uniquement l'identité vérifiée** aux services dans `X-User-Id` (uid Firebase), après avoir supprimé les en-têtes `X-User-*` envoyés par le client. Elle ne transmet ni e-mail ni nom d'affichage. Core et Realtime ne sont pas exposés : ils ne reçoivent des requêtes que de la Gateway, sur le réseau interne.
- **Le front termine l'inscription applicative avec `POST /register`**, après avoir vérifié la disponibilité du nom public. Core stocke `firebase_uid` unique et `username`, mais ni e-mail ni mot de passe.
- **WebSocket** : le premier message doit être `{"type": "auth", "token": "<jeton Firebase>"}`. Sans jeton valide sous 10 secondes, la Gateway ferme la connexion (code 4401) ; sinon elle ouvre la connexion vers Realtime avec `X-User-Id`. La Gateway vérifie aussi l'en-tête `Origin` du WebSocket.
- **Les droits applicatifs** (owner, membre) restent vérifiés par Core à chaque opération, et par Realtime (auprès de Core) à chaque abonnement à un salon.

## Alternatives

- **OIDC avec session serveur par cookie** (décision précédente) : solide, mais incompatible avec le front déjà fait. Les cookies imposent aussi une protection CSRF et une table de sessions.
- **Mots de passe gérés par nous** : autonomie complète, mais stockage, récupération et protection contre les attaques à notre charge.
- **Vérifier le jeton dans chaque service** : pas de point unique, mais logique de sécurité dupliquée, et un service oublié serait ouvert.
- **Jeton dans l'URL du WebSocket** : plus simple, mais le jeton se retrouve dans les logs et l'historique. Un ticket court à usage unique aurait demandé une émission et un stockage en plus.

## Conséquences

- Plus de sessions ni de CSRF côté back : un jeton dans un en-tête n'est pas envoyé automatiquement par le navigateur, contrairement à un cookie.
- Firebase devient une dépendance externe : s'il est indisponible, plus personne ne peut se connecter. Les clés publiques de Firebase sont mises en cache par `firebase-admin`.
- Un jeton Firebase dure une heure et ne peut pas être révoqué avant : la déconnexion supprime le jeton côté front, et le WebSocket est fermé.
- La sécurité repose sur le fait que Core et Realtime ne sont pas accessibles directement : seuls la Gateway et le front exposent un port dans `docker-compose.yml`.
- Changer de fournisseur d'identité ne toucherait que le front et la Gateway.
- Les fonctionnalités nécessitant une adresse e-mail doivent passer par Firebase ou demander une nouvelle décision explicite de minimisation des données.
