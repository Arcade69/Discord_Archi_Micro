# Gateway

Seul point d'entrée de l'API (port 8000 sur la machine). Pour lancer tout le projet, voir le [README à la racine](../README.md).

## Rôle

- **Vérifie le jeton Firebase** de chaque requête (`Authorization: Bearer <jeton>`) avec `firebase-admin` : signature, émetteur, audience et expiration. Seul l'identifiant du projet Firebase est nécessaire.
- **Transmet uniquement l'identifiant vérifié** aux services dans `X-User-Id`. L'e-mail et le nom provenant de Firebase ne sont pas transmis ni stockés par Core. Les en-têtes `X-User-*` envoyés par le client sont supprimés.
- **Route** `/presence` et le WebSocket `/ws` vers Realtime, et tout le reste vers Core.
- **Bloque** les routes `/internal/*`, réservées aux appels entre services.
- **Gère le CORS** pour le front.

WebSocket : le premier message doit être `{"type": "auth", "token": "<jeton Firebase>"}`. Sans jeton valide sous 10 secondes, la connexion est fermée avec le code 4401. Ensuite, la Gateway recopie les messages dans les deux sens entre le client et Realtime.

## Variables d'environnement

| Variable | Défaut | Rôle |
|---|---|---|
| `FIREBASE_PROJECT_ID` | (obligatoire) | Projet Firebase dont on accepte les jetons |
| `CORE_URL` | `http://core:8000` | Adresse de Core |
| `REALTIME_URL` | `http://realtime:8000` | Adresse de Realtime |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | Origines du front autorisées, séparées par des virgules |
