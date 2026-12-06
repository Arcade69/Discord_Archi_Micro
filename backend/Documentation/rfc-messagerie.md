# RFC 001 — Messagerie communautaire textuelle

**Statut : brouillon, en discussion.** Auteur : équipe projet. Les valeurs proposées ne sont pas des décisions approuvées ni des fonctionnalités existantes.

## Problème et objectifs

Permettre à de petits groupes de communiquer par salons textuels, avec un historique persistant et des mises à jour en temps réel, sans exposer leurs échanges à des non-membres. Couvrir le socle du cours 1 et les exigences du sujet : interface accessible, exploitation, sécurité et documentation permettant la reprise.

**Hors périmètre MVP :** voix, vidéo et fonctionnalités listées comme futures dans [architecture](./architecture.md). Aucune garantie de haute disponibilité ni de reprise exhaustive des événements en cas de coupure.

## Proposition

React/Vite existant, backend Python modulaire en une instance, PostgreSQL primaire et fournisseur OpenID Connect (OIDC) externe. Le frontend sert l'interface et appelle le backend ; le backend gère une session opaque et l'accès aux données. Interface HTTP JSON pour les opérations et WebSocket pour les changements. Aucun mot de passe utilisateur n'est stocké par l'application.

### Identité et autorisation

Proposer OIDC Authorization Code avec PKCE : le navigateur est redirigé vers le fournisseur, qui gère inscription et connexion. Le backend valide `state`, `nonce`, signature, émetteur, audience et expiration du jeton d'identité ; il associe `(issuer, sub)` à un utilisateur interne et crée une session serveur. Une inscription nécessite un fournisseur permettant effectivement la création de compte. Prévoir une configuration locale de démonstration et la procédure d'enregistrement du client et de l'URI de retour.

Cookie de session opaque aléatoire `HttpOnly`, `Secure`, `SameSite=Lax`, chemin `/`, durée et rotation définies avant livraison ; secrets uniquement dans la configuration. Déconnexion : invalider la session côté serveur et effacer le cookie, fermer les sockets associés. Au-delà du cookie SameSite, protéger toutes les mutations par jeton CSRF lié à la session et contrôle d'Origin ; ne jamais journaliser cookie, code OIDC ou jeton. Utiliser HTTPS/WSS, sauf environnement local explicitement configuré.

Les ressources applicatives exigent une session et une autorisation : identité issue de la session, jamais d'un `user_id` fourni par le client. Les routes de démarrage et retour OIDC sont publiques par nécessité ; `GET /health/live` et `GET /health/ready` sont réservées au réseau d'exploitation et ne retournent pas de données sensibles. Le service vérifie l'appartenance au serveur pour chaque lecture, écriture et abonnement ; seul le propriétaire crée un salon ou une invitation, seul l'auteur modifie/supprime son message. Retourner 401 sans session, 403 pour action interdite, 404 pour ressource inexistante ou masquée par absence d'accès. Appliquer la même politique à tous les chemins.

### Données et invariants proposés

Identifiants UUID ; dates UTC ; clés étrangères et contraintes en base :

| Entité | Champs essentiels et invariants |
|---|---|
| `users` | `id`, `issuer`, `subject`, `display_name` ; unicité `(issuer, subject)` ; pas de mot de passe. |
| `servers` | `id`, `name`, `owner_id`, `created_at` ; propriétaire obligatoire. Création du serveur et de son adhésion dans une transaction. Pas de transfert ou suppression au MVP. |
| `memberships` | `server_id`, `user_id`, `role` (`owner` ou `member`), `joined_at` ; clé unique `(server_id, user_id)` ; au plus un `owner` par serveur. Le propriétaire doit correspondre à `servers.owner_id` : transaction et contrainte adaptée ou trigger en base ; tester les écritures concurrentes. |
| `channels` | `id`, `server_id`, `name`, `created_at` ; nom unique dans le serveur. |
| `messages` | `id`, `channel_id`, `author_id`, `content`, `created_at`, `updated_at` ; modification et suppression réservées à l'auteur. Suppression physique au MVP ; événement de suppression éphémère après commit. |
| `invitations` | `id`, `server_id`, empreinte d'un secret aléatoire, `expires_at`, `revoked_at` ; conserver uniquement l'empreinte, ne jamais journaliser le lien. Réutilisable jusqu'à expiration/révocation ; transaction et unicité d'adhésion. |
| `sessions` | Identifiant opaque stocké sous forme d'empreinte, utilisateur, expiration et révocation. |

Les changements concurrents utilisent contraintes et transactions ; l'appartenance doit être vérifiée dans la transaction de mutation. Texte non vide après retrait des espaces, au plus 4 000 caractères ; noms de serveur/salon de 1 à 100 caractères. Rendre le texte comme texte, pas comme HTML. Limites initiales proposées, ajustables. Historique par salon trié `(created_at DESC, id DESC)` avec index `(channel_id, created_at DESC, id DESC)` et curseur opaque reprenant les deux valeurs ; 50 messages par défaut, maximum 100. Lecture après écriture sur le primaire. Pas de partitionnement, réplique, cache ou moteur spécialisé sans mesure préalable.

### Contrat HTTP proposé

Préfixe `/api/v1` ; JSON UTF-8 ; dates ISO 8601 UTC. `id`, `server_id`, `channel_id`, `author_id` sont des UUID ; exemples ci-dessous schématiques. Un contrat OpenAPI exécutable reste à écrire et à maintenir pendant l'implémentation.

| Méthode et route | Entrée | Succès |
|---|---|---|
| `GET /auth/login` | — | Redirection OIDC ; initiation publique. |
| `GET /auth/callback` | paramètres OIDC | Validation, création de session puis redirection ; publique. |
| `POST /auth/logout` | CSRF | 204, session révoquée. |
| `GET /me` | — | 200 `{id,display_name,csrf_token}` ; jeton CSRF à envoyer dans `X-CSRF-Token` pour les mutations. |
| `GET /servers` | — | 200 `{items:[{id,name,role}]}` : serveurs de l'utilisateur. |
| `POST /servers` | `{name}` | 201 `{id,name,role}` ; propriétaire créé atomiquement. |
| `POST /servers/{server_id}/invitations` | — | 201 `{url,expires_at}` ; propriétaire uniquement. |
| `POST /invitations/{secret}/join` | — | 200 `{server_id,role}` si membre déjà présent, sinon 201 ; ne pas journaliser ce chemin. |
| `GET /servers/{server_id}/channels` | — | 200 `{items:[{id,server_id,name}]}`. |
| `POST /servers/{server_id}/channels` | `{name}` | 201 `{id,server_id,name}` ; propriétaire uniquement. |
| `GET /channels/{channel_id}/messages?cursor=...&limit=...` | curseur optionnel | 200 `{items:[Message],next_cursor}` ; `next_cursor` vaut `null` à la fin. |
| `POST /channels/{channel_id}/messages` | `{content}` et `Idempotency-Key` | 201 `Message` ; même clé et même requête : même résultat, même clé et requête différente : 409. |
| `PATCH /channels/{channel_id}/messages/{message_id}` | `{content}` | 200 `Message`. |
| `DELETE /channels/{channel_id}/messages/{message_id}` | — | 204 après suppression. |
| `GET /servers/{server_id}/presence` | — | 200 `{items:[{user_id,online}]}` pour les membres du serveur uniquement. |

`Message` : `{id,channel_id,author_id,content,created_at,updated_at}` ; `updated_at` est `null` avant modification. Les créations REST renvoient `Location`. Clé d'idempotence bornée, propre à l'utilisateur et à la route, stockée avec empreinte de la requête, statut et réponse dans la transaction de création ; concurrence sérialisée par contrainte unique. Rétention initiale proposée : 24 h ; après expiration un nouvel envoi peut créer un doublon. Le client réutilise la même clé uniquement pour une même tentative.

Erreurs JSON homogènes : `{"error":{"code":"FORBIDDEN","message":"Action interdite","request_id":"..."}}`. Prévoir 400 (entrée/curseur invalide), 401, 403, 404, 409, 429 avec `Retry-After`, 500 et 503 ; ne pas révéler de détails internes. Les limites de débit et leur clé sont à définir et tester. Les créations d'invitation et de serveur ne sont pas automatiquement rejouées après un timeout sans mécanisme d'idempotence équivalent.

### WebSocket et présence

`GET /ws` ouvre une connexion WSS avec cookie de session ; vérifier `Origin` contre une liste autorisée et valider la session avant l'upgrade. Sans identité ou origine autorisée : refus HTTP. Ne jamais placer le cookie ou jeton dans l'URL. À chaque abonnement `{"type":"subscribe","channel_id":"..."}`, vérifier l'appartenance ; répondre par `{"type":"subscribed","channel_id":"..."}` ou une erreur structurée. Les événements ne vont qu'aux abonnés autorisés. Réévaluer les droits à la distribution et fermer la connexion à l'expiration/révocation de session ; vérifier les sessions pendant les connexions longues. En cas d'échec de vérification, refuser la distribution.

Événements serveur versionnés, émis **après commit** :

```json
{"version":1,"type":"message.created","event_id":"uuid","channel_id":"uuid","message":{"id":"uuid","channel_id":"uuid","author_id":"uuid","content":"Bonjour","created_at":"2026-01-01T10:00:00Z","updated_at":null}}
```

`message.updated` a la même forme avec un `message` mis à jour ; `message.deleted` contient `version`, `type`, `event_id`, `channel_id` et `message_id`. Les événements peuvent être perdus ou répétés : dédupliquer par `event_id` et appliquer les créations par `message.id`. Une notification après commit n'est pas atomique avec l'envoi réseau. À la reconnexion, réabonner puis recharger l'historique récent et invalider les pages précédemment en cache ; pas de garantie de rattrapage complet, en particulier après longue coupure. La reprise durable est une fonctionnalité future distincte.

Présence en mémoire sur l'instance unique : compter les connexions authentifiées actives par utilisateur ; en ligne si au moins une connexion, hors ligne après fermeture ou expiration du heartbeat. Diffuser `{"version":1,"type":"presence.changed","event_id":"uuid","server_id":"uuid","user_id":"uuid","online":true}` aux connexions authentifiées des membres de chaque serveur concerné ; l'état initial provient de l'API de présence. Une perte réseau peut retarder le statut ; après redémarrage, l'état est reconstruit par reconnexion. Heartbeat, délai et plafond de connexions sont à fixer et tester. La présence n'est pas un attribut fiable stocké durablement sur `users`.

### Pannes, exploitation et évolution

Si la base est indisponible : readiness en échec, répondre 503, aucune confirmation de persistance ni diffusion d'un message non validé. Si OIDC est indisponible : nouvelles connexions impossibles, sessions existantes utilisables jusqu'à leur expiration si leur stockage fonctionne. Après perte WS : signaler la déconnexion, reconnexion avec backoff et jitter, puis resynchronisation décrite ci-dessus. Définir des timeouts bornés et éviter les retries aveugles sur les POST.

Logs structurés avec `request_id`, opération, statut et durée, sans contenu de message ni secret ; métriques de requêtes, erreurs, latences, connexions et erreurs de base. Liveness = processus vivant ; readiness = dépendances indispensables disponibles. Arrêt propre : cesser d'accepter de nouvelles requêtes, notifier/fermer les sockets, terminer les requêtes en cours avec délai borné. Prévoir restauration des sauvegardes et migrations expand/migrate/contract.

Pour plusieurs instances, la présence locale et le fan-out local ne suffisent plus : coordination partagée avec expirations, distribution inter-instances et autorisations revérifiées ; pour une livraison fiable, outbox transactionnelle et journal durable avec déduplication, ordre et rétention explicités. Ne pas introduire Redis, broker ou base distribuée simplement pour reproduire l'échelle de Discord.

## Alternatives et questions ouvertes

- Microservices immédiatement : déploiements indépendants mais complexité réseau et opérationnelle ; monolithe modulaire proposé pour le MVP.
- JWT dans le navigateur : vérification distribuée mais gestion de stockage, expiration et révocation ; session serveur proposée pour ce client web. Fournisseur et capacité d'inscription à confirmer.
- Polling : simple mais moins réactif ; SSE unidirectionnel possible, WebSocket proposé pour présence et événements.
- Offset : facile mais instable lorsque de nouveaux messages arrivent ; curseur proposé.
- Confirmer public, périmètre, taille des groupes, invitations et limites, hébergement, modèle exact des droits, exigences de rétention, RPO/RTO, délais de présence et objectifs de charge avec l'équipe et l'enseignant.

Si la RFC est acceptée, acter séparément les décisions dans les ADR ; une RFC refusée reste conservée avec les raisons du refus.
