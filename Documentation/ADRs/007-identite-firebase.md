# ADR 007 — Identité déléguée à Firebase, jeton vérifié par la Gateway

**Statut : accepté** le 08/12/2026, précisé le 13/12/2026 (vérification par `google-auth`, route publique de disponibilité du pseudo, changement de pseudo). Remplace l'[ADR 002](002-identite.md) « identité déléguée et session serveur » (OIDC et cookie de session).

## Contexte

- Inscription et connexion sont indispensables. Gérer nous-mêmes les mots de passe, leur stockage et leur récupération ajoute des risques sans valeur pour le projet.
- Le front utilisait déjà **Firebase Auth** (inscription par e-mail et mot de passe, connexion, réinitialisation), alors que le back attendait un fournisseur OIDC avec un cookie de session : les deux ne pouvaient pas communiquer.
- L'application est découpée en plusieurs services (voir l'[ADR 005](005-decoupage-3-services.md)) : il faut un seul endroit qui vérifie l'identité.
- Le navigateur doit aussi s'authentifier sur un WebSocket, auquel il ne peut pas ajouter d'en-tête `Authorization` (voir l'[ADR 006](006-websocket-plutot-que-sse.md)).

## Décision

- **Firebase Auth gère l'identité.** Le front connecte l'utilisateur et récupère un jeton d'identité Firebase (`getIdToken()`), qu'il envoie à chaque requête : `Authorization: Bearer <jeton>`.
- **La Gateway vérifie le jeton avec `google-auth`** (`id_token.verify_firebase_token`) : signature, émetteur, audience (l'identifiant du projet Firebase) et expiration, à partir des certificats publics de Google. Sinon, elle répond 401 (`unauthenticated`) et la requête n'atteint aucun service. Seul l'identifiant du projet est nécessaire : aucune clé secrète n'est stockée ni distribuée. La vérification, bloquante (téléchargement des certificats), est exécutée dans un thread pour ne pas bloquer la boucle d'événements.
- **La Gateway transmet uniquement l'identité vérifiée** aux services dans `X-User-Id` (uid Firebase), après avoir supprimé les en-têtes `X-User-*` envoyés par le client. Elle ne transmet ni e-mail ni nom d'affichage. Core et Realtime ne sont pas exposés : ils ne reçoivent des requêtes que de la Gateway, sur le réseau interne.
- **Inscription applicative en deux temps.** Le front vérifie d'abord la disponibilité du nom public avec `GET /usernames/{username}/available`, puis crée le compte Firebase, puis appelle `POST /register`. Core stocke `firebase_uid` (unique) et `username` (unique sans tenir compte de la casse, index sur `lower(username)`), mais ni e-mail ni mot de passe.
- **Une seule route est publique** : `GET /usernames/{username}/available`, car l'utilisateur n'a pas encore de jeton au moment de choisir son nom. La Gateway ne l'autorise que sous cette forme exacte ; toutes les autres routes exigent un jeton valide. Elle ne renvoie qu'un booléen.
- **La vérification préalable n'est qu'un confort** : la garantie d'unicité est la contrainte en base. Si deux personnes choisissent le même nom en même temps, la seconde reçoit `409 username_taken` et le front supprime le compte Firebase qu'il venait de créer.
- **Inscription interrompue** : un compte Firebase sans ligne en base (onglet fermé entre les deux étapes) reçoit `403 not_registered` sur les routes protégées, ce que le front traite en proposant de terminer l'inscription. Realtime ferme alors le WebSocket (code 4401).
- **Changement de pseudo** : `PATCH /me/username`, avec les mêmes règles de validation et la même garantie d'unicité (`409 username_taken`).
- **WebSocket** : le premier message doit être `{"type": "auth", "token": "<jeton Firebase>"}`. Sans jeton valide sous 10 secondes, la Gateway ferme la connexion (code 4401) ; sinon elle ouvre la connexion vers Realtime avec `X-User-Id`. La Gateway vérifie aussi l'en-tête `Origin` du WebSocket (code 4403).
- **Les droits applicatifs** (owner, membre) restent vérifiés par Core à chaque opération, et par Realtime (auprès de Core) à chaque abonnement à un salon.

## Alternatives

- **OIDC avec session serveur par cookie** (décision précédente) : solide, mais incompatible avec le front déjà fait. Les cookies imposent aussi une protection CSRF et une table de sessions.
- **Mots de passe gérés par nous** : autonomie complète, mais stockage, récupération et protection contre les attaques à notre charge.
- **Vérifier le jeton dans chaque service** : pas de point unique, mais logique de sécurité dupliquée, et un service oublié serait ouvert.
- **Firebase Admin SDK (`firebase-admin`)** : essayé en premier. Même pour vérifier un jeton, il cherche des credentials Google (Application Default Credentials) et échoue sans eux (`DefaultCredentialsError`). L'utiliser aurait imposé de distribuer une clé de compte de service à la Gateway, alors que la vérification n'a besoin que de clés publiques.
- **Jeton dans l'URL du WebSocket** : plus simple, mais le jeton se retrouve dans les logs et l'historique. Un ticket court à usage unique aurait demandé une émission et un stockage en plus.

## Conséquences

- Plus de sessions ni de CSRF côté back : un jeton dans un en-tête n'est pas envoyé automatiquement par le navigateur, contrairement à un cookie.
- Firebase devient une dépendance externe : s'il est indisponible, plus personne ne peut se connecter. Les certificats publics de Google sont mis en cache par `google-auth`, ce qui limite l'impact d'une indisponibilité brève.
- Un jeton Firebase dure une heure et ne peut pas être révoqué avant : sans `check_revoked`, un compte désactivé reste accepté jusqu'à l'expiration de son jeton. La déconnexion supprime le jeton côté front, et le WebSocket est fermé.
- La gestion de comptes depuis le back (suppression, désactivation, rôles par claims) n'est pas disponible. Si elle devient nécessaire, elle devra passer par un service dédié disposant d'un vrai compte de service, et non par la Gateway.
- La sécurité repose sur le fait que Core et Realtime ne sont pas accessibles directement : seuls la Gateway et le front exposent un port dans `docker-compose.yml`.
- La route publique de disponibilité permet d'énumérer les noms existants. Le risque est faible (les noms sont publics dans l'application) mais la route doit être couverte par la limitation de débit (US-34).
- Une inscription interrompue peut laisser un compte Firebase sans profil : c'est géré par `403 not_registered`, pas par un nettoyage automatique.
- Changer de fournisseur d'identité ne toucherait que le front et la Gateway.
- Les fonctionnalités nécessitant une adresse e-mail doivent passer par Firebase ou demander une nouvelle décision explicite de minimisation des données.
