# Organisation du TP et du chargement

Le [premier livrable reste la gouvernance](01_gouvernance_donnees.md).
Les collègues fournissent les datasets selon [le contrat commun](04_contrat_datasets.md).
Ce dépôt assure le contrôle, l'envoi vers les bases et l'audit final.

## Services Docker

Quatre services permanents : PostgreSQL, MongoDB, Redis et FastAPI (8000).
Un cinquième service temporaire, `chargement`, exécute les nouveaux scripts
puis se termine avec un code de succès ou d'échec.

```mermaid
flowchart TD
    D[Démarrage Docker Compose] --> B[Les trois bases deviennent saines]
    B --> A[FastAPI prépare tables et index puis devient saine]
    A --> C[Chargement : lecture des six fichiers]
    C --> P[Utilisateurs, sites puis ruches]
    P --> M[Mesures puis inspections]
    M --> R[Alertes]
    R --> V[Audit final et rapport]
```

L'API démarre avant les scripts. Sa disponibilité dépend des bases et des
structures, pas de la présence des données : cela évite une attente circulaire.

## Scripts

| Script | Rôle |
|---|---|
| `import_to_postgres.py` | Soumettre les utilisateurs, les sites puis les ruches |
| `import_to_mongo.py` | Soumettre les mesures puis les inspections |
| `import_to_redis.py` | Soumettre les alertes |
| `load_data.py` | Exécuter le chargement complet dans l'ordre et demander l'audit final |
| `client.py` | Lecture JSON, appels HTTP, découpage des lots, reprises bornées et rapports |
| `export_schemas.py` | Exporter les contrats JSON pour les collègues |

Les scripts sont des clients HTTP. Ils n'ont pas de connexion directe aux bases.
`collect_datasets.py` n'est pas utilisé, puisque la collecte relève des collègues.
Les anciens scripts d'import ne sont ni appelés ni branchés au démarrage.

## API

| Route | Fonction |
|---|---|
| `GET /health/live` | Disponibilité du processus |
| `GET /health/ready` | Disponibilité des bases et présence des tables |
| `GET /configuration/regles` | Profils de température et limites actifs |
| `POST /validation/<dataset>` | Valider sans écrire |
| `POST /imports/<dataset>` | Revalider et importer |
| `GET /verification/bases` | Auditer les données stockées, en lecture seule |
| `GET /donnees/{dataset}` | Consulter les documents, avec pagination |

Les routes de validation et d'import sont déclarées séparément pour les six
datasets ; Swagger affiche donc un corps de requête précis pour chacun.
Les champs sont vérifiés avec les modèles Pydantic, puis les services appliquent
les règles de température, de référence et de doublons.

## Échecs et reprise

Une erreur avant insertion refuse le lot concerné. PostgreSQL utilise une
transaction par lot ; MongoDB utilise les identifiants et un index unique métier ;
Redis vérifie atomiquement les clés du lot avant d'écrire les alertes.

Il n'y a pas de transaction distribuée entre les trois bases. Une panne ou
un conflit concurrent peut survenir après la réussite de lots précédents,
voire après certaines insertions MongoDB du lot courant. Le rapport le signale
et la reprise utilise les mêmes identifiants pour éviter les doublons.

Les fichiers sont montés en lecture seule. Les rapports sont écrits séparément
dans `data/rejets/`. Un conteneur API `healthy` ne signifie pas que le chargement
est terminé : vérifier le code de sortie de `chargement` et le rapport.

## Vérification réalisée

Les tests d'intégration utilisent des bases SQL et MongoDB temporaires et un
préfixe Redis réservé. Ils couvrent les références, les températures, le refus
de lots invalides, les doublons, les conflits, les alertes, l'expiration,
l'indisponibilité des bases, l'audit et la reprise des scripts.
Voir [la procédure des tests](../tests/README.md).
