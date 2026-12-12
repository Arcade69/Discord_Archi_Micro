# Realtime

Temps réel : connexions WebSocket, abonnements aux salons et présence en ligne. Pour lancer tout le projet, voir le [README à la racine](../README.md).

## Fonctionnement

- Realtime n'est **pas exposé** : la Gateway lui relaie le WebSocket `/ws` et la route `/presence` après avoir vérifié le jeton Firebase.
- À l'abonnement à un salon, Realtime demande à Core si l'utilisateur y a accès (`GET /internal/channels/{id}/access`). Realtime n'a pas de base de données.
- Chaque instance lit **tout** le stream Redis `discord:events` avec `XREAD` (sans consumer group), car un abonné peut être connecté à n'importe quelle instance. Chaque événement est envoyé au client avec l'`id` de son entrée dans le stream.
- La **présence** est stockée dans Redis, donc partagée entre les instances. Chaque connexion est valable 90 secondes et chaque message du client (dont `ping`) la prolonge. Si une instance plante, ses connexions expirent seules.

On peut donc lancer plusieurs instances de Realtime derrière la Gateway.

| Fichier | Rôle |
|---|---|
| `main.py` | Application FastAPI : `/ws`, `/presence` ; ferme les WebSockets avec 1001 à l'arrêt |
| `health.py` | `/health` (liveness) et `/ready` (readiness : Redis), arrêt propre sur SIGTERM |
| `observability.py` | Logs JSON, `request_id` reçu de la Gateway (ou lu dans l'événement Redis) |
| `stream_consumer.py` | Lecture du stream Redis en tâche de fond |
| `subscribers.py` | Abonnés de l'instance, par salon |
| `presence.py` | Présence dans Redis |
| `core_client.py` | Appels à Core |

## Variables d'environnement

Voir [.env.example](.env.example) : `CORE_URL` et `REDIS_URL`.
