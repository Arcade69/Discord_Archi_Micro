# RFC 009 — Indicateur de saisie

**Statut : acceptée et implémentée** (14/12/2026). US couvertes : 27.

## Décision

L'indicateur passe uniquement par le WebSocket. Le client envoie `{"type": "typing", "channel_id": "..."}` ; Realtime vérifie que la socket est déjà abonnée au salon, puis diffuse `{"v": 1, "id": null, "type": "typing", "data": {"channel_id", "user_id", "username"}}` aux **autres** abonnés du salon. Rien n'est écrit dans PostgreSQL ni dans Redis.

Limites de débit : le front envoie au plus un `typing` toutes les 3 secondes et jamais pour un champ vide ; Realtime ignore un `typing` du même utilisateur dans le même salon arrivé moins de 2 secondes après le précédent. Côté front, l'indicateur disparaît 5 secondes après le dernier événement, ou dès que l'auteur envoie un message.

## Pourquoi

Un indicateur n'a aucune valeur historique. L'envoyer sur le bus durable remplirait Redis Streams d'événements inutiles et ne servirait pas au rattrapage. Les événements éphémères ont donc `id: null`, que le front n'enregistre pas comme « dernier événement reçu ».

## Compromis

- **Gain** : faible latence, aucun stockage, aucune charge sur Core.
- **Coût** : état en mémoire (dernière émission par utilisateur et salon), nettoyé à la déconnexion.
- **Limite** : la diffusion est locale à l'instance de Realtime. Avec plusieurs instances, deux utilisateurs connectés à des instances différentes ne se voient pas écrire. Une évolution consisterait à publier `typing` dans un canal Redis Pub/Sub dédié (sans historique).

## Alternative

Un TTL dans Redis par utilisateur et salon (proposition initiale) aurait fonctionné en multi-instance, mais ajoute des écritures à chaque frappe pour un état de quelques secondes.

## Validation

Test d'intégration `test_typing_is_broadcast_to_other_subscribers_only` : l'émetteur ne reçoit rien, le destinataire reçoit l'événement, un second `typing` immédiat est ignoré.