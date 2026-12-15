# Frontend — Discord

Frontend de l'application de messagerie créé avec **React** et **Vite**. Avec Docker Compose, il est compilé puis servi par nginx (voir le [README principal](../README.md)). Ce fichier explique comment le lancer seul, pour développer.

## Prérequis

- **Node.js** 22 (version utilisée par la CI et le Dockerfile)
- **npm**
- Le backend lancé : `docker compose up --build -d gateway` à la racine du projet démarre la Gateway et ce dont elle dépend (Core, Realtime, PostgreSQL, Redis), sans le front Docker qui occuperait aussi le port 5173.

## Configuration

```bash
cp .env.example .env
```

Remplir les variables `VITE_FIREBASE_*` avec les mêmes valeurs que le `.env` racine. `VITE_API_URL` est l'adresse de la Gateway (par défaut `http://localhost:8000`).

## Lancer le projet

```bash
npm install
npm run dev       # http://localhost:5173
```

## Autres commandes

```bash
npm run lint      # oxlint (JS) et stylelint (CSS), aussi lancé avant chaque commit par Husky
npm run build     # build de production dans dist/
npm run preview   # sert le build localement
```

## Organisation du code

```
src/
├── App.jsx          routes (publiques : /login, /register ; protégées : /, /join, /servers/...)
├── routes/          PublicRoute et ProtectedRoute
├── pages/           pages (accueil, serveur, rejoindre, connexion, inscription, 404)
├── components/      mise en page (AppLayout), serveurs, salons, messages, membres, modales
├── context/         AuthContext (utilisateur Firebase), ServersContext (mes serveurs)
├── hooks/           useAuth, useServers, useMessages, useMembers, useWebSocket
├── services/        api.js (apiFetch, appels à la Gateway), messages.js, auth/ (Firebase)
├── styles/          CSS en couches (@layer), thème clair / sombre
└── utils/           validations, erreurs Firebase, dates, thème
```
