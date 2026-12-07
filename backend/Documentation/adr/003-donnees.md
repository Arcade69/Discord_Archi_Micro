# ADR 003 — PostgreSQL et pagination de l'historique

**Statut : proposé**, à discuter avec la [RFC 001](../rfc-messagerie.md).

## Contexte

L'historique grandit, les utilisateurs écrivent en parallèle et l'appartenance ainsi que l'idempotence imposent des invariants.

## Décision proposée

Utiliser PostgreSQL primaire, contraintes et transactions ; indexer l'historique par `(channel_id, created_at DESC, id DESC)` et paginer par curseur opaque `(created_at, id)`. Lire sur le primaire pour la cohérence lecture-après-écriture.

## Alternatives

- Offset : simple mais pages instables sous nouvelles écritures et coût croissant en profondeur.
- Base distribuée spécialisée : capacité potentielle supérieure, mais complexité prématurée sans mesures.
- Réplique de lecture : décharge le primaire mais peut exposer des données en retard.

## Conséquences

Un index accélère l'accès au prix d'écritures et de stockage supplémentaires ; le curseur ne permet pas de sauter directement à une page arbitraire. Le primaire unique est un point de panne : sauvegardes, restauration et objectifs RPO/RTO sont nécessaires. Mesurer avant réplication ou partitionnement.
