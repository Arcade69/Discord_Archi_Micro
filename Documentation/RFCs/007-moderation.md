# RFC 007 — Modération et signalements

**Statut : proposée, non implémentée.** US : 22 et 23.

## Proposition

Autoriser l'owner à masquer le message d'un membre en ajoutant une action de modération non destructive. Conserver `moderator_id`, raison, date et ancien état dans une table dédiée. Un membre peut créer un signalement ; une contrainte unique empêche les doublons `(message_id, reporter_id)`.

L'owner voit les signalements ouverts puis les clôt en `dismissed` ou `actioned`. Chaque action publie un événement après transaction.

## Compromis

- **Gain** : traçabilité et conservation des preuves sans supprimer immédiatement les données.
- **Coût** : règles de conservation, accès aux journaux et responsabilité des modérateurs.
- **Limite** : aucune politique de contenu ni procédure d'appel n'est encore définie.

## Alternative

Supprimer physiquement les messages signalés serait simple, mais détruirait l'audit et compliquerait la résolution d'un signalement abusif.

## Validation future

Tester la suppression par un non-owner (403), le doublon de signalement et l'absence de contenu sensible dans les réponses publiques.
