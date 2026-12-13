# RFC 003 — Identité Firebase et frontière de confiance

**Statut : acceptée et implémentée.** US couvertes : 01, 02, 03.

## Décision

Firebase Auth gère l'inscription et la connexion. Le client envoie un jeton Firebase dans `Authorization: Bearer ...`. La Gateway vérifie signature, projet, émetteur et expiration, puis transmet uniquement `X-User-Id`. Aucun mot de passe, e-mail ni session serveur n'est conservé dans PostgreSQL.

## Pourquoi

Le frontend utilisait déjà Firebase. Une vérification unique à la Gateway évite de dupliquer la sécurité et rend inutiles les cookies de session et la protection CSRF.

## Compromis

- **Gain** : identité déléguée, aucun secret de compte de service et pas de stockage de mots de passe.
- **Coût** : Firebase devient requis pour les nouvelles connexions.
- **Limite** : un jeton Firebase reste accepté jusqu'à son expiration et Core/Realtime supposent qu'ils sont protégés du réseau public.

## Alternatives

OIDC avec cookie de session était prévu dans la première RFC, mais ne correspondait pas au front. Gérer des mots de passe locaux aurait augmenté les responsabilités de sécurité.

## Preuves

Décision : [ADR 007](../ADRs/007-identite-firebase.md). Commits : `295902e`, `062c3d5`, `f80d077`, `4488d21`.
