# RFC 011 — Pièces jointes

**Statut : proposée, non implémentée.** US : 16 et 17.

## Proposition

Ajouter un service Files avec stockage S3-compatible, par exemple MinIO. L'upload utilise une URL présignée après contrôle du type, de la taille et des droits. Le frontend confirme ensuite l'upload ; Core rattache la pièce à un message dans une transaction.

Les téléchargements utilisent une URL signée de cinq minutes. La suppression du message supprime l'accès puis planifie l'effacement du fichier.

## Compromis

- **Gain** : les octets ne traversent ni la Gateway ni PostgreSQL.
- **Coût** : nouveau service, cycle de nettoyage et antivirus éventuel.
- **Limite** : une uploadation orpheline peut exister si l'utilisateur ne confirme pas le message.

## Alternative

Stocker les fichiers dans PostgreSQL simplifie la cohérence, mais augmente les sauvegardes, la mémoire et le trafic de la base.

## Validation future

Tester 10 Mo, type interdit, URL expirée, message supprimé, upload incomplet et accès après retrait du serveur.
