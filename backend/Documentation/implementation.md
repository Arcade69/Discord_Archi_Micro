# Document d'implémentation

**Statut : plan proposé, non réalisé.** Périmètre et critères produit : [architecture](./architecture.md). Contrats et invariants : [RFC 001](./rfc-messagerie.md). Les ADR sont des brouillons tant qu'ils ne sont pas approuvés.

## Dépendances et ordre

```mermaid
flowchart LR
    A[1. Valider périmètre et contrats] --> B[2. Fondations et données]
    A --> C[3. Identité et session]
    B --> C
    B --> D[4. Serveurs, membres et salons]
    C --> D
    D --> E[5. Messages et historique]
    E --> F[6. Temps réel et présence]
    C --> F
    A --> G[7. Interface React]
    C --> G
    D --> G
    E --> G
    F --> G
    F --> H[8. Validation et livraison]
    G --> H
```

1. **Cadrage.** Faire valider les exigences, utilisateurs, limites et ADR ; choisir le fournisseur OIDC, le framework backend et l'hébergement. Rédiger OpenAPI et exemples WS à partir de la RFC, convenir des champs et erreurs avec le frontend. Livrable : contrat versionné et scénarios acceptés.
2. **Fondations et données.** Initialiser l'application Python, configuration séparée des secrets, PostgreSQL, migrations et tests. Créer le schéma et l'index de pagination ; implémenter logs, métriques, santé et arrêt propre. Tester migration sur base vide et restauration d'une sauvegarde isolée. Dépend de 1.
3. **Identité.** Configurer le fournisseur et le flux OIDC, créer les utilisateurs, sessions et protections CSRF/Origin. Tester connexion, inscription via fournisseur, expiration, déconnexion et accès non authentifié. Dépend de 1 et du stockage de session de 2.
4. **Communautés.** Créer serveurs et adhésions atomiquement ; invitations, salons et autorisation au niveau serveur. Tester concurrence des adhésions, invitation expirée/révoquée et accès croisés. Dépend de 2 et 3.
5. **Messages.** Implémenter CRUD autorisé, validation, clé d'idempotence et historique par curseur. Tester accès auteur/non-auteur, double requête, collisions de clés et pagination pendant de nouvelles écritures. Dépend de 4.
6. **Temps réel et présence.** Authentifier WS, abonnements et diffusion post-commit ; compter les connexions et gérer heartbeat, expiration et reconnexion. Tester deux clients autorisés, tiers non membre, deux onglets, révocation de session et perte de connexion. Dépend de 3 à 5.
7. **Frontend.** Écrans connexion, liste serveurs/salons, invitation, historique et saisie, gestion de présence et des erreurs ; responsive, clavier, thèmes. Construire d'abord avec un mock conforme au contrat, puis connecter les fonctions au fur et à mesure des étapes 3 à 6. Tester session expirée, 403/404, hors ligne et reconnexion. Dépend de 1 pour le mock, puis de 3 à 6 pour l'intégration complète.
8. **Livraison.** Automatiser les tests ciblés et de bout en bout, contrôles qualité, mesures et documentation de démarrage. Exécuter un parcours complet depuis un environnement propre : inscription/connexion, serveur, invitation, deux membres, salon, messages en temps réel et redémarrage. Vérifier qu'un tiers n'accède à aucune donnée. Dépend de 6 et 7.

## Répartition indicative

- Les deux ICC portent l'interface, son accessibilité et les tests navigateur.
- Les deux IA portent en priorité backend, données, sécurité et exploitation.
- Contrat, revue de sécurité, intégration et présentation sont partagés ; chaque membre doit comprendre l'ensemble. Valider les responsabilités réelles avec l'équipe.

## Stratégie de validation

| Niveau | Cas à automatiser ou exécuter |
|---|---|
| Unitaire | Validation des noms/textes, règles de droits, encodage et rejet de curseur, application d'événements répétés. |
| Intégration | Transactions et unicités PostgreSQL, création simultanée avec même clé, pagination stable à dates égales, vérification OIDC et expiration, CSRF, appartenance et erreurs uniformes. |
| Temps réel | Deux membres reçoivent uniquement leurs salons ; non-membre et origine étrangère refusés ; modification et suppression diffusées après commit ; plusieurs connexions et arrêt propre. |
| Bout en bout | Inscription, connexion, création, invitation, messagerie, déconnexion/reconnexion, thèmes, navigation clavier et écrans mobile. Vérifier l'absence de secrets et de texte de message dans les logs. |
| Résilience | Arrêt base, interruption WS, fournisseur OIDC indisponible, reprise après redémarrage et restauration d'une sauvegarde ; vérifier les limites explicites du rattrapage. |

Mesurer avec un jeu de données et une charge représentatifs convenus par l'équipe : fréquence d'écriture/lecture, taille d'historique, latence p95, taux d'erreur, connexions simultanées et requêtes lentes. Utiliser `EXPLAIN ANALYZE` pour l'historique et comparer avant/après index ; documenter environnement et résultats. Ne pas inventer d'objectifs de performance atteints. Fixer les seuils d'acceptation et la durée du test avant livraison.

## Définition de terminé pour le MVP

- User stories de l'architecture satisfaites et tests critiques réussis ; autorisation sur HTTP et WS démontrée.
- Aucun secret versionné ; configuration, migrations, procédure d'initialisation OIDC, démarrage, vérification, sauvegarde/restauration et arrêt documentés avec commandes effectivement testées.
- Contrats OpenAPI et événements conformes au code ; logs, métriques, santé et arrêt vérifiés.
- Limites, pannes, risques et fonctionnalités futures expliqués ; décisions validées par l'équipe et ADR actualisés selon leur cycle de vie.
- Revue d'architecture au jour 5, présentation et démonstration préparées ; documentation et code suivis dans Git avec Conventional Commits.

Après MVP, choisir une fonctionnalité future à la fois dans [architecture](./architecture.md), rédiger son contrat et ses migrations, puis l'implémenter et vérifier ses critères et ses dépendances.
