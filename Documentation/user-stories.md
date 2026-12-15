# User stories

Messagerie communautaire en texte seul, façon Discord : des **serveurs** regroupent des **membres**, qui discutent dans des **salons**, en temps réel.

**Personas.**

| Persona | Qui c'est |
|---|---|
| Visiteur | Personne qui n'a pas encore de compte ou n'est pas connectée |
| Membre | Utilisateur connecté qui a rejoint un serveur |
| Owner | Créateur d'un serveur, il a tous les droits dessus |
| Exploitant | Personne de l'équipe qui fait tourner l'application en production |

**Composants cités.** L'application est découpée en trois services (voir le [README](../README.md) et les [ADR](ADRs/)) :

- **Gateway** : seul point d'entrée ; vérifie le jeton Firebase, limite les abus et transmet chaque requête au bon service ;
- **Core** : profils, serveurs, membres, salons, invitations et messages, seul service relié à PostgreSQL ;
- **Realtime** : connexions WebSocket, abonnements aux salons et présence ;
- **Redis Streams** : bus d'événements entre Core et Realtime, qui permet aussi de rattraper les événements après une coupure.

**Format.** Chaque story suit le format du cours : « En tant que **[persona]**, je veux **[action]**, afin de **[bénéfice]** ». Chaque critère d'acceptation se lit comme un test : **Étant donné** un état de départ, **quand** une action, **alors** un résultat observable.

**Statut.**

- **Codé** : fait partie du MVP, livré dans le code.
- **Conçu** : décrit dans une spec ou une RFC, pas codé.

**Priorité (MoSCoW).**

| Badge | Priorité | Sens |
|---|---|---|
| 🔴 | Must | Indispensable |
| 🟠 | Should | Important |
| 🟢 | Could | Bonus |
| ⚪ | Won't | Pas pour ce rendu |

---

## Vue d'ensemble

**36 stories : 23 codées (MVP) et 13 conçues.**

| ID | Story (résumé) | Statut | Priorité |
|---|---|---|---|
| US-01 | S'inscrire | Codé | 🔴 Must |
| US-02 | Se connecter et se déconnecter | Codé | 🔴 Must |
| US-03 | Choisir son pseudo et son profil | Codé | 🔴 Must |
| US-04 | Créer un serveur | Codé | 🔴 Must |
| US-05 | Inviter des personnes sur son serveur | Codé | 🔴 Must |
| US-06 | Rejoindre un serveur avec un code | Codé | 🔴 Must |
| US-07 | Voir la liste de ses serveurs | Codé | 🔴 Must |
| US-08 | Quitter un serveur | Codé | 🟠 Should |
| US-09 | Renommer ou supprimer son serveur | Codé | 🟠 Should |
| US-10 | Créer, renommer, supprimer un salon | Codé | 🔴 Must |
| US-11 | Envoyer un message | Codé | 🔴 Must |
| US-12 | Lire l'historique d'un salon | Codé | 🔴 Must |
| US-13 | Modifier son message | Codé | 🟠 Should |
| US-14 | Supprimer son message | Codé | 🔴 Must |
| US-15 | Réagir à un message avec un emoji | Conçu | 🟢 Could |
| US-16 | Envoyer une pièce jointe | Conçu | 🟠 Should |
| US-17 | Télécharger une pièce jointe reçue | Conçu | 🟠 Should |
| US-18 | Recevoir les messages en temps réel | Codé | 🔴 Must |
| US-19 | Voir qui est en ligne | Codé | 🔴 Must |
| US-20 | Ne rien rater après une coupure réseau | Codé | 🟠 Should |
| US-21 | Exclure un membre | Codé | 🟠 Should |
| US-22 | Supprimer le message d'un autre (modération) | Conçu | 🟢 Could |
| US-23 | Signaler un message | Conçu | 🟢 Could |
| US-24 | Être averti quand on me mentionne | Conçu | 🟠 Should |
| US-25 | Voir les salons non lus | Conçu | 🟠 Should |
| US-26 | Rechercher un message | Conçu | 🟠 Should |
| US-27 | Voir qui est en train d'écrire | Codé | 🟢 Could |
| US-28 | Envoyer un message privé | Conçu | 🟢 Could |
| US-29 | Restreindre l'accès à un salon | Conçu | 🟢 Could |
| US-30 | Garder une appli rapide quand le nombre d'utilisateurs explose | Conçu | 🟠 Should |
| US-31 | Continuer à fonctionner quand une pièce tombe en panne | Conçu | 🟠 Should |
| US-32 | Savoir si un service est en bonne santé | Codé | 🔴 Must |
| US-33 | Diagnostiquer un problème avec les logs | Codé | 🔴 Must |
| US-34 | Être protégé contre les abus (spam) | Codé | 🟠 Should |
| US-35 | Lancer le projet avec la seule documentation | Codé | 🔴 Must |
| US-36 | Ajouter un ami | Conçu | 🟢 Could |

---

## 1. Compte et profil

### US-01 · S'inscrire
**Codé · 🔴 Must** · Firebase Auth (côté front)

En tant que **visiteur**, je veux **créer un compte avec mon email et un mot de passe**, afin de **pouvoir utiliser la messagerie**.

- **Étant donné** un email non utilisé et un mot de passe valide, **quand** je m'inscris, **alors** mon compte est créé et je suis connecté.
- **Étant donné** un email déjà utilisé, **quand** je m'inscris, **alors** un message clair m'indique que le compte existe déjà.
- **Étant donné** un nouveau compte, **quand** on regarde la base de données du back, **alors** on n'y trouve aucun mot de passe : c'est Firebase qui gère l'identité.

### US-02 · Se connecter et se déconnecter
**Codé · 🔴 Must** · Firebase Auth + vérification du jeton par la Gateway

En tant que **visiteur**, je veux **me connecter et me déconnecter**, afin de **retrouver mes serveurs et protéger mon compte**.

- **Étant donné** des identifiants corrects, **quand** je me connecte, **alors** j'accède à mes serveurs.
- **Étant donné** une requête sans jeton ou avec un jeton invalide, **quand** elle arrive sur la Gateway, **alors** elle est refusée avec une erreur 401 et n'atteint aucun autre service.
- **Étant donné** que je suis connecté, **quand** je me déconnecte, **alors** je ne peux plus appeler l'API et ma connexion WebSocket est fermée.

### US-03 · Choisir son pseudo et son profil
**Codé · 🔴 Must** · Core (profil créé à la première requête, à partir de l'identité Firebase transmise par la Gateway)

En tant que **membre**, je veux **choisir un pseudo et un nom affiché**, afin que **les autres me reconnaissent dans les discussions**.

- **Étant donné** ma première connexion, **quand** j'ouvre l'application, **alors** on me demande de créer mon profil.
- **Étant donné** un pseudo déjà pris, **quand** je le choisis lors de la création ou de la modification de mon profil, **alors** l'API répond 409 et le front m'invite à en choisir un autre.
- **Étant donné** que le pseudo `Arcade` est déjà pris, **quand** je choisis `arcade` ou `ARCADE`, **alors** le pseudo est refusé : l'unicité ne tient pas compte de la casse.
- **Étant donné** que mon pseudo actuel est `Arcade`, **quand** je le remplace par `arcade`, **alors** le changement est accepté car il appartient toujours au même utilisateur.
- **Étant donné** un pseudo qui ne respecte pas la règle (3 à 32 caractères : lettres, chiffres, `.`, `_` ou `-`), **quand** je valide, **alors** il est refusé avec la règle affichée (422).

---

## 2. Serveurs et membres

### US-04 · Créer un serveur
**Codé · 🔴 Must** · Core (module serveurs et salons)

En tant que **membre**, je veux **créer un serveur**, afin de **réunir une communauté autour d'un sujet**.

- **Étant donné** que je suis connecté, **quand** je crée un serveur avec un nom, **alors** j'en deviens l'**owner** et un salon `#general` est créé automatiquement.
- **Étant donné** un nom vide ou trop long, **quand** je valide, **alors** l'API répond 422 avec le détail de l'erreur.

### US-05 · Inviter des personnes sur son serveur
**Codé · 🔴 Must** · Core (module serveurs et salons)

En tant qu'**owner** d'un serveur, je veux **générer un code d'invitation**, afin de **faire venir d'autres personnes**.

- **Étant donné** que je suis owner d'un serveur, **quand** je génère une invitation, **alors** j'obtiens un code, avec la date d'expiration et le nombre d'utilisations maximum si je les ai fixés.
- **Étant donné** un simple membre, **quand** il essaie de générer une invitation, **alors** l'API répond 403.
- **Étant donné** un code expiré ou déjà utilisé le nombre maximum de fois, **quand** quelqu'un l'utilise, **alors** il est refusé.

### US-06 · Rejoindre un serveur avec un code
**Codé · 🔴 Must** · Core (module serveurs et salons)

En tant que **membre**, je veux **rejoindre un serveur avec un code d'invitation**, afin de **participer à ses discussions**.

- **Étant donné** un code valide, **quand** je l'utilise, **alors** je deviens membre et le serveur apparaît dans ma liste.
- **Étant donné** que je suis déjà membre, **quand** j'utilise à nouveau un code, **alors** rien ne change (pas de doublon, pas d'erreur).
- **Étant donné** des membres déjà connectés au serveur, **quand** je le rejoins, **alors** ils me voient apparaître en temps réel.

### US-07 · Voir la liste de ses serveurs
**Codé · 🔴 Must** · Core (module serveurs et salons)

En tant que **membre**, je veux **voir la liste des serveurs dont je fais partie, avec leurs salons et leurs membres**, afin de **naviguer de l'un à l'autre**.

- **Étant donné** que je suis membre de deux serveurs, **quand** j'ouvre l'application, **alors** je vois ces deux serveurs et aucun autre.
- **Étant donné** un serveur dont je ne suis pas membre, **quand** je demande ses informations, **alors** l'API répond 404 (on ne révèle pas qu'il existe).

### US-08 · Quitter un serveur
**Codé · 🟠 Should** · Core (module serveurs et salons)

En tant que **membre**, je veux **quitter un serveur**, afin de **ne plus recevoir ses messages**.

- **Étant donné** que je suis membre d'un serveur, **quand** je le quitte, **alors** il disparaît de ma liste et je ne reçois plus ses événements en temps réel.
- **Étant donné** que je suis l'owner, **quand** j'essaie de quitter, **alors** c'est refusé : je dois d'abord supprimer le serveur.

### US-09 · Renommer ou supprimer son serveur
**Codé · 🟠 Should** · Core (module serveurs et salons)

En tant qu'**owner**, je veux **renommer ou supprimer mon serveur**, afin de **le faire évoluer ou le fermer**.

- **Étant donné** que je suis owner, **quand** je renomme le serveur, **alors** tous les membres connectés voient le nouveau nom sans recharger.
- **Étant donné** que je suis owner, **quand** je supprime le serveur, **alors** il disparaît pour tous les membres.
- **Étant donné** un simple membre, **quand** il essaie, **alors** l'API répond 403.

### US-10 · Créer, renommer, supprimer un salon
**Codé · 🔴 Must** · Core (module serveurs et salons)

En tant qu'**owner**, je veux **gérer les salons de mon serveur**, afin d'**organiser les discussions par thème**.

- **Étant donné** que je suis owner, **quand** je crée un salon, **alors** il apparaît en temps réel chez tous les membres.
- **Étant donné** que je suis owner, **quand** je supprime un salon, **alors** il disparaît pour tous et ses messages ne sont plus accessibles.
- **Étant donné** un simple membre, **quand** il essaie de créer, renommer ou supprimer un salon, **alors** l'API répond 403.

---

## 3. Messages

Dans le MVP, on peut envoyer, lire, modifier et supprimer ses messages dans un salon. Les réactions et les pièces jointes sont hors MVP : conçues mais pas codées, faute de temps, elles ont chacune leur spec. Les messages privés sont décrits avec les amis, en section 6.

### US-11 · Envoyer un message
**Codé · 🔴 Must** · Core (module messages) + événement publié dans Redis Streams

En tant que **membre**, je veux **envoyer un message texte dans un salon**, afin de **discuter avec les autres membres**.

- **Étant donné** que je suis membre du serveur, **quand** j'envoie un message, **alors** il est enregistré et s'affiche chez tous les membres du salon.
- **Étant donné** un double clic ou une requête renvoyée après une coupure, **quand** la même clé d'idempotence est reçue, **alors** un seul message est créé.
- **Étant donné** un message vide ou de plus de 4000 caractères, **quand** je l'envoie, **alors** l'API répond 422.
- **Étant donné** un salon d'un serveur dont je ne suis pas membre, **quand** j'envoie, **alors** l'API répond 404.

### US-12 · Lire l'historique d'un salon
**Codé · 🔴 Must** · Core (module messages, pagination par curseur)

En tant que **membre**, je veux **lire les anciens messages d'un salon en remontant le fil**, afin de **comprendre la conversation**.

- **Étant donné** un salon de 500 messages, **quand** je l'ouvre, **alors** je vois les 50 messages les plus récents.
- **Étant donné** que de nouveaux messages arrivent pendant que je remonte, **quand** je charge la page suivante, **alors** les messages plus anciens s'affichent sans doublon ni trou.
- **Étant donné** un message de l'historique, **quand** il s'affiche, **alors** je vois son auteur et sa date, ainsi que la mention « modifié » s'il a été modifié.

### US-13 · Modifier son message
**Codé · 🟠 Should** · Core (module messages, `PATCH /messages/{id}`) + événement `message.updated` publié dans Redis Streams

En tant que **membre**, je veux **modifier un message que j'ai écrit**, afin de **corriger une erreur**.

- **Étant donné** un de mes messages, **quand** je le modifie, **alors** la nouvelle version s'affiche chez tout le monde, en temps réel, avec la mention « modifié ».
- **Étant donné** un message modifié, **quand** il s'affiche dans l'historique, **alors** je vois la mention « modifié » (le message porte une date `edited_at`).
- **Étant donné** un nouveau contenu vide ou de plus de 4000 caractères, **quand** je valide, **alors** l'API répond 422.
- **Étant donné** le message de quelqu'un d'autre ou un message supprimé, **quand** j'essaie de le modifier, **alors** l'API répond 404, comme pour un message qui n'existe pas.

### US-14 · Supprimer son message
**Codé · 🔴 Must** · Core (module messages) + événement publié dans Redis Streams

En tant que **membre**, je veux **supprimer un message que j'ai écrit**, afin de **retirer ce que je ne veux plus partager**.

- **Étant donné** un de mes messages, **quand** je le supprime, **alors** il disparaît chez tout le monde en temps réel.
- **Étant donné** le message de quelqu'un d'autre, **quand** j'essaie de le supprimer, **alors** l'API répond 404, comme pour un message qui n'existe pas.

### US-15 · Réagir à un message avec un emoji
**Conçu · 🟢 Could** · [RFC 008](RFCs/008-reactions.md)

En tant que **membre**, je veux **réagir à un message avec un emoji**, afin de **répondre rapidement sans écrire**.

- **Étant donné** un message dans un salon, **quand** j'ajoute la réaction 👍, **alors** le compteur 👍 apparaît sous le message et augmente chez tous les membres connectés, en temps réel.
- **Étant donné** que j'ai déjà mis 👍 sur ce message, **quand** je clique à nouveau sur 👍, **alors** ma réaction est retirée et le compteur diminue.
- **Étant donné** que j'ai déjà mis 👍, **quand** la même requête d'ajout arrive deux fois, **alors** ma réaction n'est comptée qu'une fois.
- **Étant donné** un message d'un serveur dont je ne suis pas membre, **quand** j'essaie d'y réagir, **alors** l'API répond 404.

### US-16 · Envoyer une pièce jointe
**Conçu · 🟠 Should** · [RFC 011](RFCs/011-pieces-jointes.md) (stockage de fichiers MinIO, compatible S3)

En tant que **membre**, je veux **joindre un fichier ou une image à un message**, afin de **partager un document avec les membres du salon**.

- **Étant donné** une image de 2 Mo, **quand** je la joins à un message et que je l'envoie, **alors** le message s'affiche chez tous les membres avec l'aperçu de l'image.
- **Étant donné** un fichier PDF, **quand** je le joins à un message, **alors** le message affiche son nom, son type et sa taille.
- **Étant donné** un fichier de plus de 10 Mo ou d'un type interdit (par exemple un exécutable), **quand** je le joins, **alors** il est refusé avec la limite à respecter (413 ou 415).
- **Étant donné** un fichier en cours d'envoi, **quand** l'envoi échoue, **alors** le message n'est pas publié et je peux réessayer.

### US-17 · Télécharger une pièce jointe reçue
**Conçu · 🟠 Should** · [RFC 011](RFCs/011-pieces-jointes.md)

En tant que **membre**, je veux **télécharger une pièce jointe envoyée dans un salon**, afin de **consulter le document chez moi**.

- **Étant donné** un message avec une pièce jointe dans un salon de mon serveur, **quand** je clique sur la pièce jointe, **alors** le fichier se télécharge avec son nom d'origine.
- **Étant donné** une personne qui n'est pas membre du serveur, **quand** elle essaie d'ouvrir le lien du fichier, **alors** l'accès est refusé.
- **Étant donné** un lien de téléchargement reçu il y a plus de 5 minutes, **quand** je l'ouvre, **alors** il a expiré et l'application en redemande un nouveau automatiquement.
- **Étant donné** un message supprimé, **quand** quelqu'un essaie de télécharger sa pièce jointe, **alors** le fichier n'est plus accessible.

---

## 4. Temps réel et présence

### US-18 · Recevoir les messages en temps réel
**Codé · 🔴 Must** · Realtime (WebSocket relayé par la Gateway) + bus Redis Streams. Les actions (envoyer, supprimer…) passent en REST vers Core ; le WebSocket sert à recevoir les événements.

En tant que **membre**, je veux **voir les nouveaux messages arriver sans recharger la page**, afin de **discuter de façon fluide**.

- **Étant donné** deux membres abonnés au même salon, **quand** l'un envoie un message, **alors** l'autre le voit apparaître en moins d'une seconde.
- **Étant donné** un message modifié ou supprimé, **quand** le changement a lieu, **alors** il apparaît aussi en temps réel chez les membres abonnés au salon.
- **Étant donné** un nouveau salon, un nouveau membre ou un serveur renommé, **quand** le changement a lieu, **alors** Core publie l'événement (`channel.*`, `member.*`, `server.*`) et Realtime le diffuse, mais le front ne l'affiche qu'au prochain chargement de la liste (rechargement ou changement de serveur).
- **Étant donné** que je suis connecté, **quand** l'application ouvre le WebSocket, **alors** son premier message est `{"type": "auth", "token": "<jeton Firebase>"}`, car un navigateur ne peut pas ajouter d'en-tête `Authorization` à un WebSocket ; la Gateway vérifie ce jeton avant de relayer la connexion à Realtime.
- **Étant donné** un WebSocket sans jeton, avec un jeton invalide ou sans message `auth` dans les 10 secondes, **quand** il s'ouvre, **alors** la connexion est fermée avec le code 4401.
- **Étant donné** un salon d'un serveur dont je ne suis pas membre, **quand** je demande à m'y abonner, **alors** l'abonnement est refusé (Realtime vérifie les droits auprès de Core) et je ne reçois aucun événement de ce salon.

### US-19 · Voir qui est en ligne
**Codé · 🔴 Must** · Realtime (présence dans Redis, partagée entre les instances, durée de vie de 90 s)

En tant que **membre**, je veux **voir quels membres du serveur sont en ligne ou hors ligne**, afin de **savoir qui peut me répondre maintenant**.

- **Étant donné** un membre hors ligne, **quand** son application ouvre le WebSocket, **alors** il passe « en ligne » chez les autres.
- **Étant donné** un membre en ligne, **quand** il ferme tous ses onglets, **alors** il passe « hors ligne » ; **quand** il perd la connexion sans prévenir, **alors** il passe « hors ligne » au bout de 90 secondes au plus, car sa présence n'est plus renouvelée par les `ping`.
- **Étant donné** un membre connecté sur deux onglets (deux WebSocket ouverts), **quand** il en ferme un seul, **alors** il reste « en ligne ».
- **Étant donné** deux membres connectés à deux instances Realtime différentes, **quand** l'un regarde qui est en ligne, **alors** il voit l'autre.

### US-20 · Ne rien rater après une coupure réseau
**Codé · 🟠 Should** · Realtime + front (id Redis Streams porté par chaque événement)

En tant que **membre**, je veux **que l'application se reconnecte toute seule et récupère les messages manqués**, afin de **ne rien rater après une coupure**.

- **Étant donné** que je suis connecté, **quand** la connexion est perdue, **alors** un bandeau « reconnexion… » s'affiche et l'application réessaie automatiquement, de plus en plus espacé.
- **Étant donné** que chaque événement porte comme `id` son identifiant dans le stream Redis, **quand** le WebSocket se rouvre après une coupure, **alors** l'application se réabonne à ses salons puis envoie le dernier id reçu : `{"type": "resume", "last_id": "…"}`.
- **Étant donné** une coupure courte, **quand** l'application envoie `resume`, **alors** Realtime relit le stream depuis cet id (1 000 événements au plus) et renvoie les événements manqués des salons abonnés, qui s'affichent, puis `{"type": "resumed"}`.
- **Étant donné** une coupure trop longue (l'id n'est plus conservé dans le stream Redis, ou plus de 1 000 événements à rattraper), **quand** l'application envoie `resume`, **alors** Realtime répond `{"type": "resume_failed"}` et l'application recharge l'historique du salon en REST.

### US-27 · Voir qui est en train d'écrire
**Codé · 🟢 Could** · Realtime (événement `typing` éphémère, jamais enregistré) + front · [RFC 009](RFCs/009-indicateur-saisie.md)

En tant que **membre**, je veux **voir « Léa est en train d'écrire… »**, afin de **savoir qu'une réponse arrive**.

- **Étant donné** un membre dans le salon, **quand** il tape un message, **alors** le front envoie `{"type": "typing", "channel_id": "…"}` sur le WebSocket et l'indicateur s'affiche chez les autres abonnés du salon, pas chez lui.
- **Étant donné** un membre qui tape longtemps, **quand** il envoie plusieurs `typing`, **alors** Realtime n'en diffuse qu'un toutes les 2 secondes au plus.
- **Étant donné** l'indicateur affiché, **quand** le membre arrête de taper pendant 5 secondes ou envoie son message, **alors** l'indicateur disparaît tout seul.

---

## 5. Modération

### US-21 · Exclure un membre
**Codé · 🟠 Should** · Core (module serveurs et salons)

En tant qu'**owner**, je veux **exclure un membre de mon serveur**, afin de **protéger ma communauté**.

- **Étant donné** un membre de mon serveur, **quand** je l'exclus, **alors** il perd immédiatement l'accès aux salons et aux événements temps réel du serveur.
- **Étant donné** un simple membre, **quand** il essaie d'exclure quelqu'un, **alors** l'API répond 403.
- **Étant donné** que je suis owner, **quand** j'essaie de m'exclure moi-même, **alors** c'est refusé.

### US-22 · Supprimer le message d'un autre membre
**Conçu · 🟢 Could** · [RFC 007](RFCs/007-moderation.md)

En tant qu'**owner**, je veux **supprimer n'importe quel message de mon serveur**, afin de **retirer un contenu inapproprié**.

- **Étant donné** le message d'un membre, **quand** je le supprime en tant qu'owner, **alors** il disparaît pour tous, et l'action est tracée (qui, quand).
- **Étant donné** un simple membre, **quand** il essaie, **alors** l'API répond 403.

### US-23 · Signaler un message
**Conçu · 🟢 Could** · [RFC 007](RFCs/007-moderation.md)

En tant que **membre**, je veux **signaler un message**, afin que **l'owner puisse le traiter**.

- **Étant donné** un message inapproprié, **quand** je le signale, **alors** l'owner le voit dans une liste de signalements.
- **Étant donné** que j'ai déjà signalé ce message, **quand** je le signale à nouveau, **alors** aucun doublon n'est créé.

---

## 6. Fonctionnalités conçues (non codées)

Les amis et les messages privés vont ensemble : ils sont décrits ici pour être développés en même temps, après le rendu.

### US-36 · Ajouter un ami
**Conçu · 🟢 Could** · [RFC 006](RFCs/006-amis-messages-prives.md) ; module Core à créer

En tant que **membre**, je veux **ajouter un autre utilisateur en ami**, afin de **le retrouver facilement et pouvoir lui écrire en privé**.

- **Étant donné** le profil d'un membre d'un serveur que je partage avec lui, **quand** je lui envoie une demande d'ami, **alors** il la voit apparaître en temps réel dans ses demandes reçues.
- **Étant donné** une demande reçue, **quand** je l'accepte, **alors** nous apparaissons chacun dans la liste d'amis de l'autre ; **quand** je la refuse, **alors** elle disparaît sans prévenir l'autre personne.
- **Étant donné** une demande déjà envoyée ou une personne déjà amie, **quand** j'envoie une nouvelle demande, **alors** aucun doublon n'est créé.
- **Étant donné** un ami, **quand** je le retire de ma liste, **alors** il disparaît aussi de la liste de l'autre.

### US-28 · Envoyer un message privé
**Conçu · 🟢 Could** · [RFC 006](RFCs/006-amis-messages-prives.md) ; Core et Realtime

En tant que **membre**, je veux **écrire en privé à un autre utilisateur**, afin d'**avoir une conversation hors d'un serveur**.

- **Étant donné** le profil d'un ami ou d'un membre d'un serveur que je partage avec lui, **quand** je clique sur « Envoyer un message », **alors** une conversation privée s'ouvre entre nous deux.
- **Étant donné** qu'une conversation existe déjà avec cette personne, **quand** j'en ouvre une nouvelle, **alors** c'est la même qui est rouverte.
- **Étant donné** une conversation privée ouverte, **quand** j'envoie un message, **alors** l'autre personne le reçoit en temps réel, sans recharger la page, et personne d'autre ne le reçoit.
- **Étant donné** une conversation privée de 500 messages, **quand** je l'ouvre puis remonte le fil, **alors** l'historique se charge par pages de 50, comme dans un salon.
- **Étant donné** que j'ai des conversations privées, **quand** j'ouvre l'application, **alors** je les vois dans une liste à part, séparée de mes serveurs.
- **Étant donné** une conversation privée entre deux personnes, **quand** une troisième personne essaie de la lire, **alors** l'accès est refusé (404).

### US-24 · Être averti quand on me mentionne
**Conçu · 🟠 Should** · [RFC 010](RFCs/010-notifications-non-lus.md)

En tant que **membre**, je veux **être notifié quand quelqu'un écrit `@monpseudo`**, afin de **ne pas rater ce qui me concerne**.

- **Étant donné** que je suis en ligne, **quand** on me mentionne, **alors** le message est mis en évidence et le salon affiche un badge.
- **Étant donné** que je suis hors ligne, **quand** on me mentionne, **alors** je reçois une notification push.
- **Étant donné** un serveur que j'ai mis en sourdine, **quand** on écrit dedans, **alors** je ne reçois que les mentions.

### US-25 · Voir les salons non lus
**Conçu · 🟠 Should** · [RFC 010](RFCs/010-notifications-non-lus.md)

En tant que **membre**, je veux **voir quels salons ont des messages non lus**, afin de **savoir où aller en priorité**.

- **Étant donné** de nouveaux messages dans un salon que je n'ai pas ouvert, **quand** je regarde la liste des salons, **alors** ce salon apparaît en gras avec un compteur.
- **Étant donné** un salon non lu, **quand** je l'ouvre, **alors** le compteur revient à zéro, sur tous mes appareils.

### US-26 · Rechercher un message
**Conçu · 🟠 Should** · [RFC 012](RFCs/012-recherche.md)

En tant que **membre**, je veux **rechercher des messages par mots-clés dans un serveur**, afin de **retrouver une information**.

- **Étant donné** des messages contenant « réunion », **quand** je cherche « réunion », **alors** je les vois du plus récent au plus ancien.
- **Étant donné** un salon ou un serveur auquel je n'ai pas accès, **quand** je fais une recherche, **alors** aucun de ses messages n'apparaît.
- **Étant donné** un message supprimé, **quand** je fais une recherche quelques secondes après, **alors** il n'apparaît plus dans les résultats.

### US-29 · Restreindre l'accès à un salon
**Conçu · 🟢 Could** · [RFC 013](RFCs/013-permissions-salon.md)

En tant qu'**owner**, je veux **rendre un salon privé ou en lecture seule**, afin de **réserver certaines discussions**.

- **Étant donné** un salon privé, **quand** un membre non autorisé ouvre le serveur, **alors** il ne voit pas ce salon et ne reçoit pas ses messages.
- **Étant donné** un salon en lecture seule, **quand** un membre essaie d'y écrire, **alors** l'API répond 403.

---

## 7. Montée en charge et disponibilité

Ces stories ne sont pas codées. Elles sont développées dans les RFC, car le sujet demande de montrer comment l'application tient la charge si elle a du succès.

### US-30 · Garder une appli rapide quand le nombre d'utilisateurs explose
**Conçu · 🟠 Should** · [RFC 014](RFCs/014-montee-en-charge.md)

En tant que **membre**, je veux **que l'application reste rapide même avec beaucoup d'utilisateurs**, afin de **continuer à discuter normalement**.

- **Étant donné** une hypothèse de charge chiffrée (par exemple 100 000 connectés et 1 000 messages par seconde en pic), **quand** on lit la RFC, **alors** elle explique quel composant sature en premier et comment on le multiplie.
- **Étant donné** plusieurs exemplaires d'un service derrière un répartiteur de charge, **quand** l'un d'eux reçoit une requête, **alors** il la traite sans dépendre des autres (services sans état).
- **Étant donné** deux membres connectés sur deux instances Realtime différentes, **quand** l'un envoie un message, **alors** l'autre le reçoit. Ce critère est déjà rendu possible par le code : chaque instance Realtime lit tout le stream Redis, et la présence est stockée dans Redis.

### US-31 · Continuer à fonctionner quand une pièce tombe en panne
**Conçu · 🟠 Should** · [RFC 015](RFCs/015-disponibilite-pannes.md)

En tant que **membre**, je veux **que l'application reste utilisable même si une partie tombe en panne**, afin de **ne pas perdre mes messages**.

- **Étant donné** que Redis, PostgreSQL, Firebase ou une instance Realtime tombe, **quand** on lit la RFC, **alors** elle décrit ce qui marche encore, ce qui ne marche plus et comment on revient à la normale.
- **Étant donné** un service qui ne répond plus, **quand** une requête lui est destinée, **alors** la Gateway répond une erreur claire (502 ou 504) au lieu d'attendre indéfiniment.

---

## 8. Exploitation (prêt pour la production)

Ces stories viennent des attendus du cours (jour 1) : une application prête pour la production.

### US-32 · Savoir si un service est en bonne santé
**Codé · 🔴 Must** · Tous les services

En tant qu'**exploitant**, je veux **interroger l'état de chaque service**, afin de **savoir s'il faut le redémarrer**.

- **Étant donné** un service démarré, **quand** j'appelle `/health`, **alors** il répond 200 ; **quand** j'appelle `/ready`, **alors** il répond 200 seulement si ses dépendances répondent (Core : PostgreSQL et Redis ; Realtime : Redis ; Gateway : Core et Realtime), sinon 503 avec la dépendance en échec.
- **Étant donné** un service qui reçoit SIGTERM (`docker stop`), **quand** il s'arrête, **alors** `/ready` passe à 503, les requêtes en cours se terminent (10 s au plus) et Realtime ferme les WebSockets avec le code 1001 pour que les clients se reconnectent.
- **Étant donné** le `docker-compose.yml`, **quand** un service n'est pas en bonne santé, **alors** les services qui en dépendent attendent avant de démarrer (healthchecks).
- **Étant donné** un service qui traite des requêtes, **quand** il reçoit un signal d'arrêt, **alors** il termine les requêtes en cours avant de s'arrêter.

### US-33 · Diagnostiquer un problème avec les logs
**Codé · 🔴 Must** · Tous les services

En tant qu'**exploitant**, je veux **suivre une requête d'un service à l'autre**, afin de **trouver rapidement l'origine d'une erreur**.

- **Étant donné** une requête qui traverse plusieurs services, **quand** je lis les logs, **alors** chaque ligne est en JSON et porte le même identifiant de requête (`request_id`) : créé par la Gateway si l'en-tête `X-Request-ID` est absent, transmis à Core et Realtime, et ajouté aux événements Redis pour que Realtime le reprenne (voir ADR 010).
- **Étant donné** une requête qui contient un jeton et un message, **quand** je lis les logs, **alors** je n'y trouve ni le jeton ni le contenu du message.
- **Étant donné** n'importe quelle erreur de l'API, **quand** elle est renvoyée, **alors** elle a toujours le même format JSON : `{"error": {"code": "...", "message": "...", "request_id": "..."}}`.

### US-34 · Être protégé contre les abus
**Codé · 🟠 Should** · Gateway (rate limiting avec slowapi, compté par adresse IP)

En tant qu'**exploitant**, je veux **limiter le nombre de requêtes par adresse IP**, afin d'**éviter le spam et la surcharge**.

- **Étant donné** un client qui a envoyé 60 messages dans la minute, **quand** il en envoie un 61e, **alors** il est refusé avec une erreur 429 et le message n'est pas enregistré.
- **Étant donné** les routes sensibles, **quand** un client dépasse leur limite (créer un serveur 10/min, créer un salon 30/min, rejoindre un serveur 20/min, renommer un serveur 10/min, supprimer un serveur 5/min), **alors** il reçoit aussi une erreur 429.
- **Étant donné** toutes les autres routes, **quand** un client dépasse 100 requêtes par minute, **alors** il reçoit une erreur 429.

### US-35 · Lancer le projet avec la seule documentation
**Codé · 🔴 Must** · README + docker-compose

En tant qu'**exploitant** (ou correcteur), je veux **lancer tout le projet en suivant le README**, afin de **le tester sans l'aide de l'équipe**.

- **Étant donné** une machine avec Docker, **quand** je suis le README, **alors** tout le projet démarre avec une seule commande.
- **Étant donné** le dépôt Git, **quand** je cherche des secrets, **alors** je n'en trouve aucun : un fichier `.env.example` liste toutes les variables à remplir.
