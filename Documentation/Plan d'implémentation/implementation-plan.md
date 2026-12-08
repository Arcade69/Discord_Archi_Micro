# Plan d'implémentation

**Ce qu'on construit, et dans quel ordre.**

Back-end d'une messagerie communautaire façon Discord, en microservices Python / FastAPI.
Rendu le **mardi 15 décembre 2026 à 20 h**. Oral le 16 décembre.

Ce document complète les [user stories](user-stories.md) : chaque étape renvoie aux US qu'elle livre.

---

## 1. Périmètre

| | Dans le périmètre (codé) | Hors périmètre |
|---|---|---|
| **Compte** | Inscription et connexion via Firebase, profil et pseudo | Mot de passe stocké chez nous (c'est Firebase qui gère l'identité) |
| **Serveurs** | Créer, inviter, rejoindre, lister, quitter, renommer, supprimer, salons, exclure un membre | Permissions par salon (US-29) |
| **Messages** | Envoyer, lire l'historique (curseur), supprimer, messages privés | Modifier (US-13), réactions (US-15), pièces jointes (US-16, US-17), recherche (US-26) |
| **Temps réel** | Flux SSE (Server-Sent Events), présence, reconnexion avec rattrapage | Indicateur de saisie (US-27), notifications et non-lus (US-24, US-25) |
| **Modération** | Exclure un membre | Supprimer le message d'un autre (US-22), signaler (US-23) |
| **Exploitation** | `/health` et `/ready`, logs JSON avec `request_id`, erreurs `problem+json`, rate limiting, Docker + docker-compose, README | Déploiement multi-instances réel (décrit dans les RFC US-30 et US-31) |

Ce qui est hors périmètre n'est **pas codé mais conçu** : chaque fonctionnalité a sa spec ou sa RFC (voir la section 3).

Le front est un projet à part. Il dépend seulement du contrat d'API (OpenAPI) et des événements SSE décrits ici. Les actions passent toutes par l'API REST, le flux SSE ne sert qu'à recevoir.

---

## 2. Les étapes et leurs dépendances

```mermaid
flowchart LR
    S0["0 · Socle commun"] --> S1["1 · API Gateway"]
    S0 --> S2["2 · Users"]
    S1 --> S2
    S2 --> S3["3 · Guilds & Channels"]
    S3 --> S4["4 · Messages"]
    S3 --> S5["5 · Realtime"]
    S4 --> S5
    S5 --> S6["6 · Prêt pour la prod"]
    D["Docs : ADR, RFC, specs"] -.-> S6
```

Une flèche se lit « est nécessaire à ». La ligne « Docs » avance en parallèle de tout le reste.

| # | Étape | Ce qu'on livre | Dépend de | US couvertes | Cible | Qui |
|---|---|---|---|---|---|---|
| 0 | **Socle commun** | Dépôt, Conventional Commits, docker-compose avec PostgreSQL (un schéma par service) et Redis. Un modèle de service FastAPI réutilisé partout : `/health`, `/ready`, logs JSON avec `request_id`, erreurs `application/problem+json`, arrêt propre, configuration par variables d'environnement, `.env.example`. Une petite fonction commune pour publier un événement sur Redis Streams. | — | US-32, US-33 (base), US-35 (base) | 08–09/12 | |
| 1 | **API Gateway** | Vérification du jeton Firebase (401 sinon), transmission de l'identité aux services, routage, rate limiting (429 + `Retry-After`), délais d'attente (502 / 504 si un service ne répond pas). | 0 | US-01, US-02, US-34 | 09/12 | |
| 2 | **Users** | Profil à la première connexion, pseudo unique (409) et validé (422), lecture du profil d'un autre utilisateur. | 0, 1 | US-03 | 09–10/12 | |
| 3 | **Guilds & Channels** | Serveurs (création avec `#general`, liste, renommer, supprimer), invitations avec expiration, rejoindre sans doublon, quitter, exclure, salons (créer, renommer, supprimer). Règles owner / membre (403, 404). Publie un événement sur le bus à chaque changement. | 2 | US-04, US-05, US-06, US-07, US-08, US-09, US-10, US-21 | 10–11/12 | |
| 4 | **Messages** | Envoi avec clé d'idempotence, historique par curseur (pages de 50), suppression de son message. Conversation privée = salon à deux membres sans serveur, rouverte si elle existe déjà. Vérifie l'appartenance auprès de Guilds. Publie les événements sur le bus. | 3 | US-11, US-12, US-14, US-28 | 11–12/12 | |
| 5 | **Realtime** | Flux SSE vers le front (les commandes restent en REST). Authentification par ticket court dans l'URL (le navigateur ne peut pas mettre d'en-tête sur un flux SSE) : le front le demande en REST avec son jeton Firebase, puis ouvre le flux avec. Lecture du bus Redis Streams et envoi des événements aux seuls membres concernés, chaque événement portant son id Redis Streams. Rattrapage après une coupure grâce à `Last-Event-ID`, que le navigateur renvoie tout seul en se reconnectant. Présence dans Redis, liée à la connexion SSE : en ligne tant qu'un flux est ouvert (plusieurs onglets possibles), hors ligne une minute au plus après la fermeture du dernier. | 3, 4 | US-18, US-19, US-20 (et la partie temps réel de US-06, US-09, US-10, US-14, US-21, US-28) | 12–13/12 | |
| 6 | **Prêt pour la prod** | README pas à pas, lancement en une commande, vérification qu'aucun secret n'est dans le dépôt, `request_id` suivi d'un bout à l'autre, scénario de démo de bout en bout, tests des cas d'erreur des US. | 1 à 5 | US-33, US-35 | 14/12 | |
| D | **Docs** (en parallèle) | ADR des choix structurants, RFC montée en charge et disponibilité, specs des fonctionnalités conçues, schéma d'architecture, OpenAPI de chaque service. | — | US-30, US-31 + toutes les US « Conçu » | 08–14/12 | |

**Le 15/12** est gardé comme marge : relecture, dernier test « depuis zéro » sur une machine propre en suivant le README, envoi des liens avant 20 h.

### Points de vigilance

- **L'OpenAPI de chaque service sort dès son étape**, pas à la fin : le front en a besoin pour avancer en parallèle.
- **Les événements du bus sont fixés à l'étape 3**, même si Realtime arrive plus tard. Il suffit d'écrire leur nom et leur contenu (par exemple `message.created`, `channel.deleted`, `member.kicked`) dans une spec.
- **Les notes sont individuelles et lues dans les commits** : découpez chaque étape en petits commits, avec le bon auteur, et répartissez les services pour que chacun en ait un.

---

## 3. Au-delà du socle : comment le projet continuerait

Ces fonctionnalités sont conçues, pas codées. Chacune est documentée assez précisément pour qu'une autre équipe puisse la reprendre. L'ordre ci-dessous est celui dans lequel on les ferait, avec ce dont chacune a besoin.

| Ordre | Suite | Dépend de | US | Document |
|---|---|---|---|---|
| A | **Modifier son message**, puis **modération** (supprimer le message d'un autre avec trace, signaler) | Étape 4 | US-13, US-22, US-23 | Spec édition, spec modération |
| B | **Réactions emoji** | Étape 4, étape 5 | US-15 | Spec réactions |
| C | **Indicateur de saisie** (événement éphémère, jamais stocké) | Étape 5 | US-27 | Spec indicateur de saisie |
| D | **Non-lus et mentions**, puis notifications push | Étapes 4 et 5, nouveau service Notifications qui lit le bus | US-25, US-24 | Spec notifications |
| E | **Pièces jointes** (stockage MinIO, compatible S3, liens de 5 minutes) | Étape 4, nouveau service Files | US-16, US-17 | Spec pièces jointes |
| F | **Recherche** (index alimenté par le bus, suppressions répercutées) | Étape 4, nouveau service Search | US-26 | Spec recherche |
| G | **Permissions par salon** (privé, lecture seule) | Étape 3 | US-29 | Spec permissions |
| H | **Montée en charge et pannes** : plusieurs instances de chaque service sans état, plusieurs instances Realtime reliées par le bus (chacune garde ses flux SSE), comportement quand Redis, PostgreSQL ou Firebase tombe | Toutes les étapes | US-30, US-31 | RFC montée en charge, RFC disponibilité |

A, B et C prolongent directement ce qui existe. D, E et F ajoutent chacun un nouveau service branché sur le bus, sans toucher aux services existants : c'est l'intérêt du bus. H ne change pas les fonctionnalités, il explique comment l'application tient si elle a du succès.
