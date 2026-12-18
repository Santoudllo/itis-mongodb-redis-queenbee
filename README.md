# QueenBee — PostgreSQL, MongoDB, Redis et FastAPI

Projet pédagogique : les collègues fournissent les datasets ; ce dépôt les
vérifie, les importe dans les bases appropriées et contrôle les données stockées.

Un [jeu du Sénégal, du Cameroun et de Côte d'Ivoire](Docs/05_sources_donnees.md)
est fourni dans `data/datasets/` : géographie réelle, météo de modèle,
données apicoles fictives signalées et alertes calculées.

## Documentation à lire

1. [Gouvernance des données](Docs/01_gouvernance_donnees.md) : finalités et règles.
2. [Organisation du chargement](Docs/02_organisation_tp.md).
3. [Implémentation et commandes](Docs/03_structure_implementation.md).
4. **[Contrat JSON à transmettre aux collègues](Docs/04_contrat_datasets.md)**.
5. [Modèle PostgreSQL](Docs/postgresql.md).

## Membre de l'équipe

Noms des membres du Groupe :

- FRANCIS KENNE TSASSE 
- SOUFIANE BENHABBOUL
- JIOKENG WOTEU STEVE ROVANOL


## Code de l'API

Le code est regroupé dans `app/` :

- `main.py` : toutes les routes FastAPI.
- `modeles.py` : les formats JSON attendus.
- `validation.py` : les contrôles avant insertion et l'import.
- `verification.py` : la consultation et l'audit.
- `postgres.py`, `mongo.py`, `redis.py` : les accès aux bases.
- `config.py` et `outils.py` : configuration et fonctions communes.

Pour comprendre un import, suivre **main → modeles → validation → base**.

## Préparer les données

Conserver le `.env` existant. Pour une nouvelle installation, créer `.env`
à partir de `.env.example` et choisir un mot de passe.

Déposer ces fichiers JSON UTF-8 dans `data/datasets/` :

```text
dataset-utilisateurs.json
dataset-sites.json
dataset-ruches.json
dataset-mesures.json
dataset-inspections.json
dataset-alertes.json
```

Chaque fichier est un tableau d'objets ; `[]` exprime une famille sans données.
Les [schémas JSON](Docs/contrats/) expliquent le format attendu.

Renseigner les plages de température dans `config/temperature_profiles.json`.
Le fichier actif est vide au départ : une température sans profil correspondant
est refusée. L'exemple de configuration est réservé aux simulations.

## Démarrer

Prérequis : Docker et Docker Compose. Depuis la racine du projet :

```bash
docker compose up -d --build
docker compose ps -a
docker compose logs chargement
```

Les trois bases démarrent, puis l'API prépare les tables et index. Le service
temporaire `chargement` lit les fichiers et appelle les imports FastAPI dans
l'ordre : utilisateurs → sites → ruches → mesures → inspections → alertes.
Il demande ensuite l'audit final.

Le chargement est réussi quand il affiche `Exited (0)` et un rapport de statut
`ok`. Un fichier manquant ou un lot refusé entraîne un échec explicite.
Les rapports se trouvent dans `data/rejets/`. L'API peut être saine même si
les données ne sont pas encore fournies.

## Relancer un chargement

Après réception ou correction des fichiers :

```bash
docker compose run --rm chargement
```

Une relance avec les mêmes identifiants ignore les doublons identiques.
Un identifiant réutilisé avec un autre contenu est refusé sans écrasement.
Les lots déjà réussis restent présents si un lot ultérieur échoue.

## API et consultation

Documentation interactive : **[http://localhost:8000/docs](http://localhost:8000/docs)**.

| Routes | Utilité |
|---|---|
| `GET /health/live`, `GET /health/ready` | Disponibilité |
| `GET /configuration/regles` | Profils de température et limites actifs |
| `POST /validation/<dataset>` | Vérifier sans écrire |
| `POST /imports/<dataset>` | Vérifier puis importer |
| `GET /verification/bases` | Auditer les données déjà présentes |
| `GET /donnees/{dataset}` | Consulter les documents avec pagination |

Les six noms de datasets sont `utilisateurs`, `sites`, `ruches`, `mesures`,
`inspections` et `alertes`. Swagger affiche un modèle JSON précis pour chacun.

## Bases

| Service | Depuis l'ordinateur | Stockage du TP |
|---|---|---|
| PostgreSQL | `localhost:5433` | Base `POSTGRES_DB` : utilisateurs, sites, ruches |
| MongoDB | `localhost:27017` | Base `queenbee_tp` : mesures, inspections |
| Redis | `localhost:6379` | Préfixe `queenbee:alerte:`, expiration absolue |
| FastAPI | `localhost:8000` | API |

Les anciennes collections MongoDB dans `queenbee` sont conservées. Le nouveau
processus utilise uniquement les scripts décrits dans cette documentation.
La configuration et les fichiers `.env` ne doivent pas être publiés avec leurs
secrets.

## Tests

Voir [la procédure des tests d'intégration](tests/README.md).
Les tests créent des bases et clés temporaires dédiées, puis les nettoient.
Ils couvrent aussi le chargement complet par HTTP et sa relance.

