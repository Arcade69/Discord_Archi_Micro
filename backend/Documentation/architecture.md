# Architecture et périmètre du projet

**Statut : proposition à valider par l'équipe.** Ce document décrit une cible, pas l'état du code.

## Contexte et sources

Le sujet final laisse le choix du public et du périmètre. Le cours 1 présente un socle précis de messagerie textuelle et des fonctionnalités à concevoir sans nécessairement les développer. Ce document retient ce socle comme proposition de MVP. Le cours 2 guide les choix d'API et d'authentification ; le cours 3 guide ceux de stockage et de cohérence. En cas de divergence, confirmer les consignes avec l'enseignant : le cours 1 mentionne notamment des groupes de cinq, tandis que le sujet final indique quatre étudiants (2 ICC et 2 IA).

**État constaté dans le dépôt :** interface React/Vite de démonstration ; backend Python affichant un message au démarrage ; dépendances backend vides. Aucun service de messagerie, fournisseur d'identité ou base de données opérationnel n'a été constaté. L'esquisse de base existante suggère notamment utilisateurs, serveurs, salons et messages ; le modèle ci-dessous la précise et ne présume pas d'un choix Firebase.

**Public cible proposé :** petits groupes d'étudiants qui organisent leurs discussions textuelles dans des communautés privées. Les objectifs de capacité et limites de ce document sont des hypothèses initiales, à tester et à faire valider, non des résultats mesurés.

## MVP proposé : à réaliser

| Fonction | User story et critères d'acceptation |
|---|---|
| Compte et connexion | En tant que visiteur, je crée mon compte chez le fournisseur d'identité ou m'y connecte ; au retour, mon profil applicatif est créé ou retrouvé et je peux me déconnecter. Sans session valide, les ressources privées sont inaccessibles. |
| Serveur et invitation | En tant qu'utilisateur, je crée un serveur et en deviens propriétaire. Je peux générer un lien d'invitation ; une personne authentifiée peut le rejoindre, sans doublon d'adhésion. Un lien invalide, expiré ou révoqué est refusé. |
| Salons | En tant que propriétaire, je crée un salon textuel dans mon serveur. Un membre peut lister et ouvrir les salons du serveur ; un non-membre ne peut ni les voir ni y accéder. |
| Messages | En tant que membre, je consulte l'historique paginé et j'envoie un message ; je peux modifier ou supprimer mes propres messages, mais pas ceux d'autrui. Un rechargement retrouve les messages persistés. |
| Temps réel | Lorsque deux membres consultent le même salon, la création, la modification et la suppression d'un message apparaissent sans rechargement complet. Un non-membre ne reçoit aucun événement. |
| Présence | Un membre peut voir les autres membres en ligne ou hors ligne dans son serveur. Plusieurs onglets d'une même personne ne doivent pas provoquer un passage hors ligne tant qu'un onglet valide reste connecté. |
| Interface | L'application est responsive et accessible au clavier, propose les thèmes clair et sombre, signale les erreurs et affiche des pages adaptées aux ressources inexistantes ou inaccessibles. |

Deux rôles seulement : `owner` et `member`, propres à chaque serveur. Le propriétaire possède aussi les droits d'un membre. Transfert de propriété, exclusion de membres et suppression de serveur sont hors MVP ; aucune interface ne doit prétendre les fournir. Le propriétaire ne peut pas quitter son serveur dans le MVP. Une page de déconnexion et les routes de santé nécessaires à l'exploitation font exception à la protection des ressources privées selon leur usage décrit dans la RFC.

## Cible de déploiement initiale

```mermaid
flowchart LR
    U[Navigateur React / Vite] -->|HTTPS : API et session| B[Backend Python : application modulaire]
    U -->|WSS : événements| B
    B -->|OIDC : connexion| I[Fournisseur d'identité]
    B -->|transactions et historique| P[(PostgreSQL primaire)]
    B --> O[Logs structurés et métriques]
```

Le backend est **un seul processus applicatif et une seule instance** pour le MVP, avec modules identité/session, communautés et invitations, messages, temps réel et présence. Il peut être séparé plus tard suivant les besoins mesurés ; il ne s'agit pas encore de microservices déployés indépendamment. PostgreSQL est proposé, pas encore installé. Un reverse proxy TLS et une sauvegarde externe sont nécessaires en déploiement réel. La perte de l'instance interrompt le temps réel ; l'historique validé en base reste disponible après reprise.

```mermaid
erDiagram
    USER ||--o{ MEMBERSHIP : possede
    SERVER ||--o{ MEMBERSHIP : contient
    USER ||--o{ SERVER : proprietaire
    SERVER ||--o{ CHANNEL : contient
    CHANNEL ||--o{ MESSAGE : contient
    USER ||--o{ MESSAGE : auteur
    SERVER ||--o{ INVITATION : propose
```

Une appartenance est unique par `(server_id, user_id)` ; chaque serveur a exactement un propriétaire également membre. Messages et salons sont rattachés à un seul serveur via le salon. Une invitation ne contient pas de mot de passe utilisateur. Les propositions détaillées d'accès, contraintes et contrats figurent dans la [RFC](./rfc-messagerie.md).

## Fonctionnalités conçues pour après le MVP

Les éléments ci-dessous ne sont pas inclus dans le MVP. Les priorités, durées et limites restent à valider.

| Fonction / user story | Proposition suffisamment détaillée pour reprise | Dépendances et critères |
|---|---|---|
| Permissions par salon | Propriétaire : définir les membres autorisés à lire et écrire un salon. Ajouter ACL `(channel_id, user_id, can_read, can_write)` ; défaut = droits du serveur. Vérifier à chaque opération et abonnement WS ; révoquer les abonnements actifs lors d'un changement. | Adhésions, autorisation centralisée ; un membre refusé ne voit ni historique ni événements, y compris après révocation. |
| Indicateur de saisie | Membre : voir que quelqu'un écrit. Événement éphémère `typing` par salon, limité en fréquence, expirant après quelques secondes sans renouvellement ; pas d'écriture en base. | WS et ACL ; disparition après arrêt ou déconnexion ; ne jamais révéler la saisie à un non-autorisé. |
| Notifications | Membre : être informé d'un message quand absent. Préférences par utilisateur/salon, événements durables après commit, worker et enregistrements de notification avec clé de déduplication. Définir délai et rétention avant choix du canal de livraison. | Outbox, file durable, préférences ; une reprise ne crée pas de doublon visible ; respecter les droits avant affichage/envoi. |
| Recherche | Membre : retrouver des messages autorisés par mots-clés. Commencer par recherche plein texte PostgreSQL, indexer après mesure, retourner résultats paginés filtrés par autorisations ; définir langue et limites de requêtes. | Messages et ACL ; aucun résultat issu d'un salon interdit ; mesurer latence avant moteur dédié. |
| Pièces jointes | Membre : joindre un fichier à un message. Téléversement contrôlé vers stockage objet privé, métadonnées en base, limites de taille/type, analyse antivirus avant publication, URLs temporaires et autorisation à chaque accès. Prévoir nettoyage des fichiers orphelins. | Stockage objet, traitement asynchrone, politique de rétention ; fichier refusé ou en attente non accessible. |
| Messages directs | Deux utilisateurs : échanger en privé. Conversation à deux participants avec paire canonique unique, messages et contrôle d'accès spécifique ; définir blocage et suppression avant livraison. | Identité, messages ; une tierce personne ne peut ni lire ni s'abonner. |
| Réactions | Membre : ajouter ou retirer une réaction. Table unique `(message_id, user_id, emoji)` ; opérations idempotentes, événements après commit et contrôle des droits du salon. | Messages et WS ; double ajout ne crée qu'une réaction. |
| Reprise fiable après déconnexion | Membre : retrouver tous les changements manqués. Journal durable ordonné par salon, séquence monotone transactionnelle, curseur et API de rattrapage incluant modifications et suppressions ; retention, expiration et resynchronisation complète à définir. Dédupliquer et traiter les événements répétés. | Journal durable, déploiement multi-instance ; tester coupures, doublons, curseurs périmés et changements de droits. |

## Étapes et exploitation

L'ordre détaillé, les dépendances et la validation se trouvent dans le [document d'implémentation](./implementation.md). Les choix à discuter sont dans la [RFC](./rfc-messagerie.md) et les [ADR proposés](./adr/README.md).

Avant livraison : documenter les véritables prérequis, variables sans secrets, migrations, démarrage, compte de test, vérifications et arrêt dans le dépôt ; automatiser tests et contrôles ; fournir un jeu de démonstration non sensible. Aucun ensemble de commandes de démarrage complet n'est encore disponible. Sauvegarder la base hors de l'hôte et tester régulièrement une restauration isolée. Cibles RPO/RTO et alertes sont à définir avant une mise en production ; un seul processus et une seule base ne constituent pas une haute disponibilité.

**Cadre du sujet :** code et documents versionnés ensemble, Git et Conventional Commits avec auteurs identifiables, revue d'architecture au jour 5 ; échéance indiquée au 15 décembre 2026 à 20 h et oral le 16 décembre (15 min de présentation, 30 min de questions), à reconfirmer.
