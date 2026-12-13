# RFC 009 — Indicateur de saisie

**Statut : proposée, non implémentée.** US : 27.

## Proposition

Réserver cet indicateur au WebSocket : le client envoie `typing.start` avec le salon, puis Realtime le diffuse aux autres abonnés avec une durée de vie courte dans Redis. Aucun événement n'est écrit dans PostgreSQL.

Le frontend limite l'émission à une fois toutes les quelques secondes ; Realtime supprime automatiquement l'indicateur après expiration.

## Compromis

- **Gain** : faible latence, absence de données historiques inutiles.
- **Coût** : état éphémère supplémentaire dans Redis.
- **Limite** : un indicateur peut rester affiché brièvement après une coupure ; il n'est pas une preuve fiable de saisie.

## Alternative

Envoyer chaque frappe sur le bus durable augmenterait le trafic et remplirait Redis Streams d'événements sans valeur historique.

## Validation future

Tester l'expiration, le débit abusif, le départ du salon et l'absence de fuite entre salons.
