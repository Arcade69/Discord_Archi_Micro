# ADR 004 — WebSocket pour les événements et la présence

**Statut : proposé**, à discuter avec la [RFC 001](../rfc-messagerie.md).

## Contexte

Les messages doivent apparaître sans rechargement et la présence doit tenir compte de plusieurs onglets. Les connexions peuvent être interrompues ou survivre à une session expirée.

## Décision proposée

Utiliser un WebSocket authentifié par session et Origin vérifiée, abonnements autorisés par salon, événements après commit et présence éphémère comptée sur l'unique instance. À la reconnexion, recharger l'historique récent et invalider les pages en cache.

## Alternatives

- Polling : simplicité, mais davantage de requêtes et latence.
- SSE : flux serveur simple, mais communication client séparée et gestion de présence à ajouter.
- Broker et journal durable dès le départ : meilleure base pour reprise et multi-instance, mais complexité et exploitation supplémentaires.

## Conséquences

Des événements peuvent être perdus ou dupliqués ; la resynchronisation MVP ne garantit pas la reprise exhaustive. La présence peut être temporairement périmée après coupure. Authentification continue, gestion de déconnexion, limites et heartbeat sont indispensables ; plusieurs instances exigent coordination et diffusion partagées.
