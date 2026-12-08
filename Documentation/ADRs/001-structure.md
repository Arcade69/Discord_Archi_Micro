# ADR 001 — Backend modulaire à instance unique

**Statut : proposé**, à discuter avec la [RFC 001](../rfc-messagerie.md).

## Contexte

Le projet démarre avec un backend Python presque vide, une équipe limitée et un MVP de messagerie. Le cours autorise un monolithe structuré et demande de justifier le passage à l'échelle.

## Décision proposée

Construire une application Python à modules identité, communautés, messages et temps réel, déployée en une seule instance pour le MVP, avec responsabilités et contrats explicites.

## Alternatives

- Microservices déployés dès le départ : isolation et déploiement indépendant, au prix d'appels réseau, cohérence distribuée et exploitation supplémentaires.
- Monolithe sans frontières : plus rapide initialement, mais séparation et tests futurs plus difficiles.

## Conséquences

Développement et transactions simplifiés, mais panne unique et capacité limitée. Présence et diffusion locales ne fonctionnent pas entre instances. Mesurer les besoins avant extraction ; une évolution multi-instance nécessite coordination partagée, distribution inter-instances et, si fiabilité requise, outbox/journal durable.
