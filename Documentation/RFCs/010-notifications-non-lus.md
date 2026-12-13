# RFC 010 — Notifications et non-lus

**Statut : proposée, non implémentée.** US : 24 et 25.

## Proposition

Stocker dans Core une position de lecture par utilisateur et salon. Core compare l'identifiant du dernier message lu pour calculer les non-lus. Un service Notifications séparé consomme `message.created`, extrait les mentions autorisées et applique les préférences de sourdine.

Les utilisateurs en ligne reçoivent un événement WebSocket ; le push hors ligne utilise un fournisseur à choisir. Les tokens d'appareil sont servis par un stockage dédié et ne transitent pas dans les événements métier.

## Compromis

- **Gain** : notifications découplées du parcours d'envoi.
- **Coût** : nouveau service, modèle de consentement et synchronisation multi-appareils.
- **Limite** : une notification push exige un fournisseur externe et une application cliente adaptée.

## Alternative

Calculer les mentions dans Core réduirait le nombre de services, mais ralentirait le traitement des messages avec les intégrations de notification.

## Validation future

Vérifier lecture multi-appareil, mention dans un salon masqué, doublon de consumer Redis et révocation d'un appareil.
