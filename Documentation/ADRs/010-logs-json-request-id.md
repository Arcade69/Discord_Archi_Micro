# ADR 010 — Logs JSON et `request_id` propagé, avec `observability.py` copié dans chaque service

**Statut : accepté** le 12/12/2026.

## Contexte

- L'US-33 demande de suivre une requête d'un service à l'autre : une requête du navigateur passe par la Gateway, puis Core, puis (par le stream Redis) Realtime. Sans identifiant commun, il est impossible de relier les lignes de log des trois services.
- Les logs doivent pouvoir être filtrés par un outil (`jq`, Loki…) : c'est le facteur XI des 12 facteurs vu au jour 1 du cours, *Logs* : le service écrit un flux d'événements sur stdout et ne gère pas de fichiers.
- Les logs ne doivent contenir ni jeton Firebase ni contenu de message (données personnelles).
- L'[ADR 009](009-health-duplique-par-service.md) a choisi de copier `health.py` dans chaque service plutôt que de créer une bibliothèque partagée.

## Décision

- **Une ligne JSON par log** sur stdout (`ts`, `level`, `service`, `logger`, `msg`, `request_id`, et pour les requêtes `method`, `path`, `status`, `duration_ms`).
- **La Gateway crée le `request_id`** (en-tête `X-Request-ID`) s'il est absent ou invalide (plus de 64 caractères ou caractères spéciaux), le renvoie dans la réponse et le transmet à Core et Realtime (HTTP et WebSocket). **Core l'ajoute aux événements publiés dans Redis**, et Realtime le reprend en lisant le stream. Il est aussi présent dans chaque erreur JSON.
- Le `request_id` est rangé dans une `ContextVar` : un filtre de logging l'ajoute à toutes les lignes écrites pendant la requête, sans le passer de fonction en fonction.
- **Le même fichier `observability.py` est copié dans les trois services**, pour les mêmes raisons que l'ADR 009 (chaque service se construit seul depuis son dossier, pas de couplage de déploiement).
- On ne logge que la méthode, le chemin (sans query string), le statut et la durée ; jamais d'en-tête `Authorization`, de corps de requête ni de contenu d'événement.

## Alternatives rejetées

- **Garder des logs texte** : lisibles à l'œil, mais impossibles à filtrer de façon fiable par `request_id` ou par statut.
- **OpenTelemetry (traces distribuées)** : c'est la solution complète, mais elle demande un collecteur et un backend de traces (Jaeger, Tempo) en plus ; trop d'outillage pour le délai du projet. Le `X-Request-ID` en est une version simple, et pourra être remplacé par l'en-tête `traceparent` dans un nouvel ADR.
- **Bibliothèque partagée** pour `health.py` et `observability.py` : le code commun a grossi (deux fichiers), comme l'ADR 009 l'envisageait, mais il reste court (environ 140 lignes) et stable ; les inconvénients décrits dans l'ADR 009 restent valables.

## Conséquences

- On retrouve tout le parcours d'une requête avec une seule commande : `docker compose logs | grep <request_id>`.
- Le front peut afficher le `request_id` d'une erreur, utile pour un rapport de bug.
- Comme pour `health.py`, une correction doit être reportée à la main dans les trois copies ; `diff gateway/observability.py realtime/observability.py` (et `core/app/observability.py`) permet de vérifier qu'elles n'ont pas divergé.
