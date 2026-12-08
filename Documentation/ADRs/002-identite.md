# ADR 002 — Identité déléguée et session serveur

**Statut : remplacé par l'[ADR 007](007-identite-firebase.md)** le 08/12/2026. Proposé à l'origine avec la [RFC 001](../Archives/rfc-messagerie.md).

## Contexte

Inscription et connexion sont requises ; construire la gestion des mots de passe et de leur récupération ajoute des risques. Le navigateur doit également authentifier une connexion WebSocket.

## Décision proposée

Déléguer l'identité à un fournisseur OIDC permettant l'inscription, avec Authorization Code et PKCE ; utiliser une session opaque côté serveur transmise par cookie `HttpOnly`, `Secure`, `SameSite=Lax`. Vérifier CSRF et Origin ; autoriser chaque opération et abonnement selon les droits applicatifs. Fermer les sockets lors de l'expiration ou révocation.

## Alternatives

- Mots de passe locaux : autonomie mais gestion complexe des mots de passe, récupération et protection contre les attaques.
- JWT côté navigateur : validation potentiellement locale et multi-service, mais stockage, expiration et révocation plus difficiles.
- Ticket WS à usage unique : utile sans cookie, mais exige une émission et un stockage supplémentaires.

## Conséquences

Le fournisseur et le stockage des sessions deviennent des dépendances ; prévoir leur configuration et leurs pannes. Les cookies imposent protection CSRF et contrôle strict de l'origine WS. Une session existante n'assure pas la disponibilité du fournisseur pour une nouvelle connexion.
