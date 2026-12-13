# Plan d'implémentation

**Ce qu'on construit, et dans quel ordre.**

Back-end d'une messagerie communautaire façon Discord, en microservices Python / FastAPI, et son front React.
Rendu le **mardi 15 décembre 2026 à 20 h**. Oral le 16 décembre.

Ce document complète les [user stories](user-stories.md) : chaque étape renvoie aux US qu'elle livre. L'architecture est décrite dans le [README](../README.md) et justifiée dans les [ADR](ADRs/).

---

## 1. Architecture retenue

```mermaid
flowchart LR
  U[Navigateur] -.->|inscription, connexion| FB[Firebase Auth]
  U -->|REST + WebSocket, jeton Firebase| G[Gateway]
  G -->|REST + X-User-Id| C[Core]
  G -->|WebSocket, /presence| R[Realtime]
  C --> PG[(PostgreSQL)]
  C -->|XADD| RS[(Redis Streams)]
  RS -->|XREAD| R
  R -->|présence| RS
  R -->|droits d'accès| C
```

- **Gateway** : seul point d'entrée. Vérifie le jeton Firebase (401 sinon), transmet l'identité aux services, limite les abus, route vers Core ou Realtime. Aucune logique métier.
- **Core** : profils, serveurs, membres, salons, invitations et messages. Seul service relié à PostgreSQL. Publie un événement dans Redis Streams après chaque changement.
- **Realtime** : connexions WebSocket, abonnements aux salons, présence. Lit Redis Streams et pousse les événements aux abonnés. Peut tourner en plusieurs instances.
- **Redis Streams** : bus d'événements entre Core et Realtime. Core ne connaît pas Realtime. Chaque événement a un id, qui sert au rattrapage après une coupure.

Point de départ : un monolithe FastAPI déjà structuré en couches, extrait en 3 services le 08/12 (voir l'[ADR 005](ADRs/005-decoupage-3-services.md)).

---

## 2. Périmètre

| | Dans le périmètre (codé) | Hors périmètre (conçu, pas codé) |
|---|---|---|
| **Compte** | Inscription et connexion via Firebase, profil et pseudo | Mot de passe stocké chez nous (c'est Firebase qui gère l'identité) |
| **Serveurs** | Créer, inviter (owner), rejoindre, lister, quitter, renommer, supprimer, salons, exclure un membre | Permissions par salon (US-29) |
| **Messages** | Envoyer, lire l'historique (curseur), modifier, supprimer | Messages privés (US-28), amis (US-36), réactions (US-15), pièces jointes (US-16, US-17), recherche (US-26) |
| **Temps réel** | WebSocket, présence partagée dans Redis, reconnexion avec rattrapage | Indicateur de saisie (US-27), notifications et non-lus (US-24, US-25) |
| **Modération** | Exclure un membre | Supprimer le message d'un autre (US-22), signaler (US-23) |
| **Exploitation** | `/health` et `/health/ready`, logs avec `request_id`, erreurs JSON communes, rate limiting, healthchecks, docker-compose, README | Déploiement multi-instances réel (décrit dans les RFC US-30 et US-31) |

Ce qui est hors périmètre est **conçu mais pas codé** : chaque fonctionnalité a sa spec ou sa RFC (voir la section 4).

Le front est un projet à part, codé par les ICC. Il dépend seulement du contrat d'API REST et des événements WebSocket décrits dans le README. Les actions passent toutes par l'API REST ; le WebSocket sert à recevoir les événements.

---

## 3. Les étapes et leurs dépendances

### 3.1 Découpage en services : fait le 08/12

| # | Étape | Ce qui a été livré | Commit |
|---|---|---|---|
| 1 | Documentation à la racine | Docs déplacées dans `Documentation/` | ✅ `docs: déplacer la documentation…` |
| 2 | Gateway | Nouveau service qui reçoit toutes les requêtes et les transmet à Core | ✅ `feat: ajouter le service gateway` |
| 3 | Firebase | La Gateway vérifie le jeton Firebase ; OIDC, sessions et CSRF retirés de Core ; utilisateur créé à la première requête | ✅ `feat(gateway): vérifier le jeton Firebase…` |
| 4 | Realtime | WebSocket et présence extraits dans `realtime/`, relayés par la Gateway ; Core expose une route interne de droits d'accès | ✅ `refactor(realtime): extraire le temps réel…` |
| 5 | Redis Streams | Core publie (`XADD`), chaque instance Realtime lit tout (`XREAD`) ; présence dans Redis (90 s, renouvelée par les `ping`) | ✅ `feat(core)…` et `feat(realtime)…` |
| 6 | docker-compose | Un `docker compose up --build` lance gateway, core, realtime, postgres, redis et le front ; healthchecks ; seuls la Gateway et le front exposent un port | ✅ `build: ajouter le docker-compose global…` |
| 7 | README | README racine pour lancer le projet seul, README par service, `.env.example` | ✅ `docs: ajouter le README de lancement…` |

Déjà couvert par le code à cette date : US-01, US-02, US-04, US-05, US-06, US-11, US-12, US-13, US-14, US-18, US-35, et en partie US-07 (la liste des membres manque), US-10 (création seulement), US-19, US-20, US-32, US-33.

### 3.2 La suite, jusqu'au 14/12

```mermaid
flowchart LR
    S8["8 · Core : US manquantes"] --> S9["9 · Realtime : compléments"]
    S10["10 · Gateway : abus et logs"]
    S8 --> S11["11 · Front"]
    S9 --> S11
    S8 --> S12["12 · Tests et lint"]
    S9 --> S12
    S10 --> S12
    S11 --> S14["14/12 · Test depuis zéro"]
    S12 --> S14
    D["13 · Docs : ADR, RFC, specs"] -.-> S14
```

Une flèche se lit « est nécessaire à ». Les docs avancent en parallèle de tout le reste.

| # | Étape | Ce qu'on livre | Dépend de | US couvertes | Cible | Qui |
|---|---|---|---|---|---|---|
| 8 | **Core : US manquantes** | Choisir son pseudo (unique : 409, validé : 422). Quitter un serveur, le renommer ou le supprimer, renommer ou supprimer un salon, exclure un membre, avec les règles owner / membre (403, 404). Chaque changement publie un événement (`server.updated`, `server.deleted`, `channel.created`, `channel.updated`, `channel.deleted`, `member.joined`, `member.left`, `member.kicked`). | — | US-03, US-08, US-09, US-10, US-21 | 09–11/12 | |
| 9 | **Realtime : compléments** | Événements de présence en ligne / hors ligne. Rattrapage après coupure : `subscribe` avec `last_event_id`, relecture du stream (`XRANGE`), sinon demande de resynchronisation. Fin des abonnements d'un membre qui quitte ou est exclu. | 8 (noms des événements) | US-19, US-20, partie temps réel de US-06, US-09, US-10, US-21 | 10–12/12 | |
| 10 | **Gateway : abus et logs** | Rate limiting dans Redis (10 messages en 10 s, puis 429 + `Retry-After`). Délais d'attente (502 / 504). `X-Request-ID` créé par la Gateway et transmis à chaque service ; logs en JSON partout, sans jeton ni contenu de message. | — | US-31 (partie Gateway), US-33, US-34 | 10–11/12 | |
| 11 | **Front** (ICC) | Écrans serveurs, salons et messages ; WebSocket avec `auth` puis `subscribe` ; présence ; modification et suppression de ses messages ; thème clair / sombre, responsive, accessible ; gestion des erreurs et des pages inexistantes. | 8, 9 | Partie front de toutes les US codées | 09–13/12 | |
| 12 | **Tests et lint** | Tests `pytest` par service sur les critères d'acceptation des US (cas nominaux et erreurs 401, 403, 404, 409, 422, 429), lint Python (`ruff`) et front (`oxlint`). | 8, 9, 10 | Toutes les US codées | 11–13/12 | |
| 13 | **Docs** (en parallèle) | ADR 005 à 008 (faits le 08/12), RFC montée en charge et disponibilité, specs des fonctionnalités conçues, schéma d'architecture, contrat d'API. | — | US-30, US-31 + toutes les US « Conçu » | 08–14/12 | |

**Le 14/12** : scénario de démo de bout en bout et test « depuis zéro » sur une machine propre en suivant uniquement le README (US-35).

**Le 15/12** est gardé comme marge : relecture, vérification qu'aucun secret n'est dans le dépôt, envoi des liens avant 20 h.

### Points de vigilance

- **Les noms et le contenu des événements sont fixés au début de l'étape 8**, même si Realtime les utilise plus tard. Il suffit de les écrire dans le README ou une spec.
- **Le contrat d'API est connu du front dès le début** : il est dans le README et dans `/docs` de Core en local. Toute nouvelle route y est ajoutée.
- **Les notes sont individuelles et lues dans les commits** : découpez chaque étape en petits commits, avec le bon auteur, et répartissez les étapes pour que chacun ait sa part.

---

## 4. Au-delà du socle : comment le projet continuerait

Ces fonctionnalités sont conçues, pas codées. Chacune est documentée assez précisément pour qu'une autre équipe puisse la reprendre. L'ordre ci-dessous est celui dans lequel on les ferait, avec ce dont chacune a besoin.

| Ordre | Suite | Dépend de | US | Document |
|---|---|---|---|---|
| A | **Amis et messages privés**, développés ensemble (conversation privée = salon à deux membres, sans serveur) | Étapes 8 et 9 | US-36, US-28 | [RFC 006](RFCs/006-amis-messages-prives.md) |
| B | **Modération** : supprimer le message d'un autre avec trace, signaler | Étape 8 | US-22, US-23 | [RFC 007](RFCs/007-moderation.md) |
| C | **Réactions emoji** | Étape 9 | US-15 | [RFC 008](RFCs/008-reactions.md) |
| D | **Indicateur de saisie** (événement éphémère, jamais stocké) | Étape 9 | US-27 | [RFC 009](RFCs/009-indicateur-saisie.md) |
| E | **Non-lus et mentions**, puis notifications push | Nouveau service Notifications qui lit le bus | US-25, US-24 | [RFC 010](RFCs/010-notifications-non-lus.md) |
| F | **Pièces jointes** (stockage MinIO, compatible S3, liens de 5 minutes) | Nouveau service Files | US-16, US-17 | [RFC 011](RFCs/011-pieces-jointes.md) |
| G | **Recherche** (index alimenté par le bus, suppressions répercutées) | Nouveau service Search | US-26 | [RFC 012](RFCs/012-recherche.md) |
| H | **Permissions par salon** (privé, lecture seule) | Étape 8 | US-29 | [RFC 013](RFCs/013-permissions-salon.md) |
| I | **Montée en charge et pannes** : plusieurs instances de Core et de la Gateway (sans état), plusieurs instances Realtime reliées par Redis Streams (déjà possible), comportement quand Redis, PostgreSQL ou Firebase tombe | Toutes les étapes | US-30, US-31 | [RFC 014](RFCs/014-montee-en-charge.md), [RFC 015](RFCs/015-disponibilite-pannes.md) |
| J | **Découpage complet en 5 services** : extraire Messages avec sa propre base, puis Users et Guilds & Channels | I | — | [ADR 005](ADRs/005-decoupage-3-services.md) |

A, B, C et D prolongent directement ce qui existe. E, F et G ajoutent chacun un nouveau service branché sur le bus, sans toucher aux services existants : c'est l'intérêt du bus. I et J ne changent pas les fonctionnalités : ils expliquent comment l'application tient si elle a du succès.
