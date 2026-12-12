# ADR 011 — Contrat HTTP et format uniforme des erreurs

**Statut : accepté** le 12/12/2026, précisé le 12/12/2026 après harmonisation de
l'implémentation.

## Contexte

- L'application expose une API HTTP publique derrière la Gateway. Core porte les ressources métier et Realtime porte la présence ; les deux services restent internes.
- Les cours du jour 1 demandent une API décrite, des entrées validées, des codes de statut pertinents et un format d'erreur homogène.
- Core, Realtime et la Gateway appliquent le même format d'erreur JSON, avec Pydantic/FastAPI pour valider les entrées.
- Une réponse doit permettre au front de distinguer une erreur métier, une demande invalide, une absence de permission, un conflit ou une indisponibilité.
- Les erreurs peuvent venir de plusieurs points : Gateway, Core, Realtime ou une dépendance interne.

## Alternatives rejetées

- **Codes HTTP seuls** : chaque réponse contient simplement un texte ou le format historique fourni par FastAPI. Cette option est rapide à écrire, mais les formats varient selon le service ou le mécanisme d'exception. Le front ne peut pas traiter une erreur avec fiabilité et l'ajout du `request_id` devient moins pratique.
- **RFC 7807 (`application/problem+json`)** : format standard avec `type`, `title`, `status`, `detail` et `instance`. Il est plus normalisé, mais plus complexe à introduire dans les trois implémentations Python. Il serait redondant avec les contraintes d'un MVP déjà basé sur FastAPI et un format simple.
- **Format d'erreur propre à chaque service** : chaque service choisit ses propres champs et ses propres codes. Cette option évite une décision commune, mais rend le contrat public dépendant du service atteint. Les tests et le front doivent alors connaître plusieurs formats.

## Décision

**Format uniforme.** Le contrat HTTP public repose sur des ressources nommées, des méthodes HTTP selon leur sémantique, un format d'erreur uniforme et les codes de statut standard.

Toutes les erreurs applicatives publiques utilisent cette enveloppe :

```json
{
  "error": {
    "code": "conflict",
    "message": "Ce nom de salon existe déjà",
    "request_id": "..."
  }
}
```

- Le front lit toujours `error.code`, `error.message` et `error.request_id`, et peut transmettre ce dernier avec un rapport de bug.
- `code` est stable et adapté aux traitements de l'interface.
- `message` est destiné à un affichage humain et peut être changé sans changer le code.
- `request_id` permet de retrouver les journaux liés à l'erreur ([ADR 010](010-logs-json-request-id.md)).

### Ressources et méthodes

- Les chemins nomment des ressources : `/servers`, `/channels`, `/messages`, `/members`.
- `GET` est utilisé pour lire, `POST` pour créer, `PATCH` pour modifier et `DELETE` pour supprimer.
- Les opérations qui ne correspondent pas naturellement à une ressource restent explicites, comme `/presence`.
- L'authentification porte sur `Authorization: Bearer <jeton Firebase>` pour les routes protégées. Les droits métier restent vérifiés par Core.
- Les routes `/internal/*` ne sont jamais accessibles depuis la Gateway publique.

### Validation

- FastAPI/Pydantic valide les paramètres, les corps et les chemins avant l'exécution du service.
- Les erreurs de validation répondent en **422** avec le code stable `validation_error`.
- Les identifiants attendus sous forme d'UUID sont invalides en 422 ou 400 selon que l'erreur vient d'une entrée WebSocket ou REST, mais jamais 500.
- Les requêtes qui portent une clé `Idempotency-Key` suivent la règle définie par l'[ADR 003](003-donnees.md).
- Une route inexistante ou une méthode non autorisée est elle aussi normalisée, respectivement avec `404 not_found` et `405 method_not_allowed`.
- Une exception non traitée répond en **500** avec le code `internal_server_error` et un message générique. Le détail technique reste uniquement dans les journaux du service.

### Codes de statut

| Situation | Statut | Code stable attendu |
|---|---:|---|
| Jeton absent | 401 | `unauthenticated` |
| Jeton invalide ou expiré | 401 | `unauthenticated` |
| Utilisateur non inscrit | 403 | `not_registered` |
| Droits métier insuffisants | 403 | `forbidden` |
| Ressource inexistante | 404 | `not_found` |
| Méthode non autorisée | 405 | `method_not_allowed` |
| Demande invalide | 400 | code métier précis |
| Entrée structurée invalide | 422 | `validation_error` |
| Conflit métier ou de ressource | 409 | code précis : `conflict`, `username_taken`, `idempotency_conflict` |
| Erreur interne inattendue | 500 | `internal_server_error` |
| Dépendance indisponible | 503 | code du service ou de la dépendance |
| Service amont indisponible | 502 | `<service>_unavailable` |

Le statut HTTP reste conforme à l'erreur ; les codes stabilisés ne sont pas remplacés par des noms en majuscules au fil des couches. Les nouveaux codes métier doivent être documentés et réutilisés.

### Format commun

- Les erreurs applicatives HTTP utilisent l'enveloppe `{"error":{"code","message","request_id"}}`.
- Les réponses de santé utilisent leur format propre : elles ne sont pas des erreurs métier.
- Un WebSocket n'utilise pas ce format HTTP. Il communique les erreurs de souscription via des messages JSON avec un champ `code`, et les problèmes de connexion via les codes applicatifs 4401, 4403 et 4408.
- Toute erreur HTTP passe par les handlers communs de son service ; aucun format FastAPI `{"detail": ...}` ne doit être exposé au client.
- La Gateway conserve une réponse amont qui possède déjà l'enveloppe attendue, mais remplace son `request_id` par celui de la requête publique.
- Si un service en aval renvoie une erreur non conforme, la Gateway conserve le statut HTTP et fabrique une enveloppe normalisée sans recopier le contenu potentiellement sensible.
- Le message d'une erreur interne est volontairement générique ; le code et le `request_id` permettent d'effectuer le diagnostic dans les journaux.

### Documentation du contrat

- Chaque route FastAPI expose sa commande, ses paramètres, son corps et ses réponses dans le schéma OpenAPI de son service.
- Les services déclarent le schéma réutilisable `ErrorResponse` dans OpenAPI. Le contrat d'erreur doit y rester associé aux statuts 4xx et 5xx exposés.
- Le contrat public présenté au front doit progressivement être décrit dans le schéma OpenAPI de la Gateway : le proxy générique actuel ne remplace pas ce catalogue et les routes internes restent exclues.
- Les contrats d'événements temps réel restent séparés du contrat REST et sont décrits dans leur documentation de protocole.
- Les réponses d'erreur communes sont référencées dans OpenAPI et ne sont pas décrites une fois par route quand elles ont exactement la même structure.

## Conséquences

Ce qu'on gagne :

- Le front peut gérer les erreurs avec des identifiants stables plutôt que par comparaison de textes.
- Les logs, les réponses et les erreurs internes peuvent être reliés grâce au `request_id`.
- Les tests peuvent vérifier le statut, le code métier et l'absence de données personnelles.
- Les clients peuvent différencier une demande invalide, une absence de permission et une indisponibilité temporaire.

Ce qu'on accepte :

- Le format commun doit être conservé dans Core, Gateway et les routes concernées de Realtime.
- Les nouveaux codes métier exigent une mise à jour de la documentation et des tests.
- Un proxy HTTP doit préserver les statuts, les corps JSON et le `X-Request-ID`.
- Le contrat public de la Gateway doit rester synchronisé avec les routes qu'elle relaie.
- Les handlers d'erreur doivent être couverts pour 401, 404, 405, 422, 500, 502 et 503, en contrôlant l'enveloppe, le `request_id` dans le corps et `X-Request-ID` dans l'en-tête.
