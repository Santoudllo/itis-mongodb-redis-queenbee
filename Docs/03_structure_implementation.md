# Implémentation et utilisation

Le projet comprend l'API dans `app/`, les nouveaux clients d'import dans
`scripts/`, les contrats dans `Docs/contrats/` et les datasets à recevoir
dans `data/datasets/`.

## Démarrer

Conserver le `.env` existant. Pour une nouvelle installation, créer `.env`
à partir de `.env.example` et choisir un mot de passe avant le premier démarrage.

1. Déposer les six JSON des collègues selon [le contrat](04_contrat_datasets.md).
2. Renseigner les profils de température adaptés aux sources.
3. Depuis la racine du projet, lancer :

```powershell
docker compose up -d --build
docker compose ps -a
docker compose logs chargement
```

Le chargement s'exécute quand les bases et l'API sont prêtes. Il réussit avec
`Exited (0)`. Si les fichiers ne sont pas encore fournis, il se termine en échec
avec leur liste, sans inventer ni charger de données. Le rapport précise les
lots déjà terminés et l'erreur éventuelle.

Les données sont conservées dans les volumes. L'API applique également le
schéma PostgreSQL à un volume déjà initialisé : les nouvelles colonnes sont
ajoutées sans supprimer les tables.

## Relancer après réception ou correction des fichiers

```powershell
docker compose run --rm chargement
```

Cette commande lit les fichiers montés actuels et réutilise les mêmes règles.
Un `docker compose restart` des bases n'est pas une commande de chargement.

Les scripts peuvent aussi être lancés séparément :

```powershell
python scripts/import_to_postgres.py
python scripts/import_to_mongo.py
python scripts/import_to_redis.py
```

Ils utilisent uniquement la bibliothèque standard Python et contactent par défaut
`http://localhost:8000`. Options communes : `--api-url`, `--data-dir`,
`--report-dir` et `--batch-size`. Le script complet est
`python scripts/load_data.py`.

## Vérifier et consulter

- Documentation interactive : `http://localhost:8000/docs`.
- Description OpenAPI : `http://localhost:8000/openapi.json`.

```powershell
Invoke-RestMethod http://localhost:8000/health/ready
Invoke-RestMethod http://localhost:8000/configuration/regles
Invoke-RestMethod http://localhost:8000/verification/bases
Invoke-RestMethod 'http://localhost:8000/donnees/ruches?limit=100'
```

La validation renvoie un rapport sans insertion. Un lot métier invalide peut
être détaillé par cette route ; l'import du même lot renvoie HTTP 422.
Un identifiant contradictoire provoque HTTP 409, un lot trop grand HTTP 413,
une base ou configuration indisponible HTTP 503. Les erreurs ne recopient pas
les objets personnels bruts. Les routes ne renvoient plus HTTP 501.

## Architecture simplifiée pour le TP

Tous les fichiers Python de l'API sont directement dans `app/` :

```text
app/
  main.py           # Toutes les routes @get et @post
  modeles.py        # Formats des six datasets
  validation.py     # Températures, références, doublons et import contrôlé
  verification.py   # Audit et consultation des données stockées
  postgres.py       # Requêtes PostgreSQL
  mongo.py          # Requêtes MongoDB
  redis.py          # Clés, doublons et expiration des alertes
  config.py         # Variables du .env et paramètres
  outils.py         # JSON, dates, identifiants et erreurs communes
  __init__.py       # Identifie le dossier comme un package Python
```

Les routes sont écrites explicitement dans `main.py`, avec
`@application.get(...)` et `@application.post(...)`. Il n'y a plus de boucle
qui fabrique les routes, ni de dossiers imbriqués pour suivre une requête.
Les anciens dossiers `routes`, `schemas`, `services` et `repositories`
peuvent rester visibles comme dossiers vides locaux ; ils ne sont plus utilisés.

## Suivre une mesure dans le code

1. Dans `main.py`, la route `POST /imports/mesures` reçoit la liste de mesures.
2. Dans `modeles.py`, `Mesure` définit les champs, les types et les unités attendus.
3. Dans `validation.py`, `prepare_batch()` vérifie les valeurs, références et doublons.
4. Dans ce même fichier, `import_dataset()` appelle `mongo.write()` si le lot est valide.
5. Dans `mongo.py`, `write()` enregistre les documents et renvoie les compteurs.

Pour consulter ou auditer les données, `main.py` appelle directement les
fonctions de `verification.py`. `config.py` fournit les paramètres ;
`outils.py` regroupe les conversions techniques communes.

Les scripts d'import restent dans `scripts/`, les profils dans `config/`,
les JSON dans `data/datasets/` et les tests dans `tests/`. Les routes HTTP,
le format des fichiers et les commandes Docker gardent le même fonctionnement.

## Stockage et conservation

- PostgreSQL : base `POSTGRES_DB`, accessible depuis l'ordinateur sur le port 5433.
- MongoDB : base `queenbee_tp` par défaut, collections `mesures` et `inspections`.
- Redis : clés d'identifiants et d'événements sous `queenbee:alerte:`.
- Rapports : `data/rejets/chargement-<identifiant>.json`.

MongoDB utilise une base dédiée au contrat de ce TP. Les collections historiques
dans `queenbee` ne sont pas importées ou supprimées par ce processus.
Chaque ligne PostgreSQL garde son document normalisé et sa provenance en JSONB.

Les dates des mesures et inspections sont stockées en BSON Date. Les mesures
expirent après `MESURES_RETENTION_DAYS` depuis leur collecte (90 par défaut),
via un index TTL ; la purge MongoDB est asynchrone. Les alertes expirent à leur
date absolue, au plus tard après `ALERT_MAX_DAYS` (7 par défaut), sans prolongation
lors des relances. L'audit signale les incohérences d'expiration.

Les autres durées proposées par la gouvernance, notamment les purges de fichiers
et la suppression de fin de TP, restent des opérations à programmer ou effectuer
explicitement. Elles ne sont pas annoncées comme déjà automatisées.

## Développement local de l'API

Python 3.11 minimum ; l'image Docker utilise Python 3.13.

```powershell
docker compose stop api
docker compose up -d postgres mongodb redis
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Les paramètres locaux ont `localhost` comme hôte. Docker Compose remplace ces
hôtes par les noms des services. Après modification du code en mode Docker,
reconstruire avec `docker compose up -d --build api`.
