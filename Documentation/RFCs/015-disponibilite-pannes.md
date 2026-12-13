# RFC 015 — Disponibilité et comportement en panne

**Statut : proposée, non implémentée.** US : 31.

## Proposition

Définir des timeouts courts dans la Gateway, renvoyer 502/504 plutôt que d'attendre, et utiliser les sondes `/ready` pour retirer une instance.

## Dégradation attendue

| Panne | Comportement |
|---|---|
| Realtime | REST continue ; le direct s'arrête et le client recharge l'historique |
| Redis | Core persiste les messages mais sans diffusion ; présence et rattrapage indisponibles |
| PostgreSQL | aucune lecture ou écriture métier fiable ; Gateway/Core répondent 503 |
| Firebase | nouveaux jetons impossibles ; les jetons déjà émis restent utilisables jusqu'à expiration |
| une Gateway/Core | un répartiteur retire l'instance si plusieurs instances sont déployées |

## Compromis

- **Gain** : pannes visibles et comportement explicite.
- **Coût** : répétition et restauration à instrumenter ; disponibilité totale impossible sans répliques.
- **Limite** : aucune haute disponibilité, sauvegarde restaurée ni RPO/RTO n'est démontré dans le projet local.

## Évolution

Ajouter des répliques PostgreSQL/Redis, des sauvegardes testées, un orchestrateur et une procédure de reprise ; fixer ensuite des objectifs RPO/RTO à partir des besoins réels.
