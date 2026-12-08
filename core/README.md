# Backend — Discord

Backend Python/FastAPI avec PostgreSQL. La configuration Docker démarre aussi le
frontend React/Vite existant, qui est pour l'instant une page de démonstration et
n'est pas encore relié au backend.

## Lancement avec Docker Compose

### 1. Prérequis

- Docker et Docker Compose v2 opérationnels (`docker compose version`).
- Sous WSL : Docker Desktop démarré, avec intégration activée pour la distribution
  WSL, ou un moteur Docker installé et démarré dans WSL.
- Un fournisseur OpenID Connect (OIDC) et un client configuré sont nécessaires
  pour se connecter à l'application. Docker ne fournit pas ce service.

Dans un terminal WSL, placez-vous dans le dossier `backend` du projet :

```bash
cd "/mnt/h/Desktop/ING 3 cours/ProjetAM/Discord_Archi_Micro/backend"
docker version
docker compose version
```

Le chemin peut varier selon votre installation. `docker version` doit afficher
les informations du client **et du serveur**.

### 2. Configuration

Si `.env` n'existe pas encore, copiez l'exemple :

```bash
cp .env.example .env
```

Sinon, conservez votre fichier existant et ajoutez-y `POSTGRES_PASSWORD` si
nécessaire. Dans `.env` :

- Définissez `POSTGRES_PASSWORD` avec un mot de passe aléatoire composé de
  lettres et de chiffres uniquement. Ce mot de passe est utilisé pour créer
  l'utilisateur `discord` de la base Docker et construire son URL de connexion.
- Définissez `SESSION_SECRET` avec une valeur aléatoire d'au moins 32 caractères,
  par exemple produite par `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Pour l'authentification, configurez `OIDC_ISSUER`, `OIDC_CLIENT_ID` et
  `OIDC_CLIENT_SECRET` avec un véritable fournisseur OIDC. Enregistrez l'URL de
  retour `http://localhost:8000/auth/callback` auprès de ce fournisseur et
  indiquez-la dans `OIDC_REDIRECT_URI`. Le fournisseur doit être accessible
  depuis le conteneur **et** le navigateur. Les valeurs d'exemple ne permettent
  pas de se connecter, même si l'application démarre.
- Conservez `ALLOWED_ORIGINS=http://localhost:5173` et
  `FRONTEND_URL=http://localhost:5173` pour les adresses locales par défaut.
- Laissez `MEDIA_DATABASE_URL` vide : le stockage des images et fichiers n'est
  pas encore implémenté.

La variable `DATABASE_URL` du `.env` reste utile pour un lancement Python local.
Compose la remplace dans le conteneur backend par une URL vers le service `db` ;
`localhost` dans un conteneur ne désigne pas le PostgreSQL de WSL.

Ne partagez pas et ne versionnez pas `.env`. Les valeurs définies dans le
terminal peuvent prendre priorité sur celles du fichier pour Compose : évitez
notamment d'y définir un autre `POSTGRES_PASSWORD`.

### 3. Construire et démarrer

```bash
docker compose up --build -d
docker compose ps
docker compose logs backend
```

Au premier démarrage, PostgreSQL initialise son volume puis le backend applique
ses migrations SQL. Les données persistent dans un volume Docker après un arrêt.

- Frontend : http://localhost:5173
- API et documentation interactive : http://localhost:8000/docs
- Vérification de l'API et de PostgreSQL : http://localhost:8000/health/ready

Les services écoutent uniquement sur l'ordinateur local. Si un port est occupé,
libérez-le ou modifiez le port hôte dans `compose.yaml`.

### 4. Consulter la base et arrêter

Afficher les tables de la base Docker :

```bash
docker compose exec db psql -U discord -d discord -c '\dt'
```

Pour pgAdmin installé dans WSL : hôte `127.0.0.1`, port `5433`, base et
utilisateur `discord`, mot de passe `POSTGRES_PASSWORD`. Le port `5433` évite
le conflit avec PostgreSQL installé dans WSL sur le port habituel `5432`.

```bash
docker compose logs -f backend  # Ctrl+C pour quitter les logs
docker compose down            # arrêt ; les données du volume sont conservées
```

La base Docker est **distincte** de votre base PostgreSQL existante dans WSL :
elle ne reprend pas automatiquement ses données. Le mot de passe PostgreSQL
n'est appliqué à l'initialisation que lorsque le volume est vide ; le modifier
dans `.env` ne change pas le mot de passe d'une base déjà créée. Ne supprimez
pas le volume sans sauvegarde : cela effacerait ses données.

## Lancement du backend sans Docker

Avec Python 3.10+, PostgreSQL démarré et la base créée :

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Dans ce cas, configurez `DATABASE_URL` dans `.env` avec les identifiants de votre
base locale, par exemple `postgresql://discord:MOT_DE_PASSE@localhost:5432/discord`.
Encodez les caractères spéciaux du mot de passe dans l'URL. Le backend applique
les migrations au démarrage. `POSTGRES_PASSWORD` n'est utilisé que par Compose.
