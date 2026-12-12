# ADR 009 — Un fichier `health.py` copié dans chaque service plutôt qu'une bibliothèque partagée

**Statut : accepté** le 12/12/2026.

## Contexte

- L'US-32 demande à chaque service (Core, Gateway, Realtime) une sonde de vie `/health`, une sonde de disponibilité `/ready` qui teste ses dépendances avec un délai d'1 seconde, et un arrêt propre à la réception de SIGTERM. C'est le facteur IX des 12 facteurs vu au jour 1 du cours, *Disposability* : démarrage rapide et arrêt propre.
- Le code est le même pour les trois services : seule la liste des dépendances testées change (PostgreSQL et Redis pour Core, Core et Realtime pour la Gateway, Redis pour Realtime).
- Chaque service a son propre `Dockerfile` et se construit à partir de son seul dossier (`build: ./core`, `./gateway`, `./realtime` dans `docker-compose.yml`) : un service ne voit pas les fichiers des autres au moment du build ([ADR 005](005-decoupage-3-services.md)).

## Décision

**Le même fichier `health.py` (environ 90 lignes) est copié dans chaque service** : `core/app/health.py`, `gateway/health.py` et `realtime/health.py`. Chaque service lui passe ses propres vérifications. L'en-tête du fichier rappelle qu'il est identique dans les trois services.

## Alternatives rejetées

- **Bibliothèque commune** (un dossier `shared/` installé comme paquet pip dans chaque image) :
  - il faudrait élargir le contexte de build Docker à la racine du dépôt, ou publier le paquet quelque part, alors qu'aujourd'hui chaque service se construit seul à partir de son dossier ;
  - elle créerait un couplage de déploiement : une modification de la bibliothèque oblige à reconstruire et redéployer les trois services, ce que le découpage cherchait justement à éviter ;
  - c'est beaucoup d'outillage (version, installation, mise à jour) pour un code court et qui changera peu.
- **Garder l'ancien module `core/app/health/` dans Core seul** : la Gateway et Realtime n'auraient pas eu de sondes, et l'US-32 vise les trois services.

## Conséquences

- Chaque service reste construit et déployé indépendamment, sans dépendance de code envers les autres.
- Une correction de `health.py` doit être reportée à la main dans les trois fichiers. Le risque est qu'ils divergent sans qu'on le voie : on peut le vérifier avec `diff gateway/health.py realtime/health.py` (et de même pour `core/app/health.py`).
- Si le code commun grossit (logs, configuration, client Redis…), une bibliothèque partagée pourra être reconsidérée dans un nouvel ADR.
