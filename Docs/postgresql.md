# Le modèle PostgreSQL

Ce schéma a été préparé avant la précision des consignes. Lire d'abord
[la gouvernance des données](01_gouvernance_donnees.md), premier livrable du TP,
puis [l'organisation des contrôles et chargements](02_organisation_tp.md).

Le nouveau TP répartit les données entre PostgreSQL (utilisateurs, sites,
ruches), MongoDB (mesures, inspections) et Redis (alertes). FastAPI permet
de les consulter sur le port 8000 et applique les contrôles avant insertion.
Le fonctionnement est décrit dans [la structure d'implémentation](03_structure_implementation.md)
et le [contrat JSON](04_contrat_datasets.md).

Les anciens scripts MongoDB/Redis ne font pas partie du nouveau processus.
Aucune donnée existante de MongoDB ou Redis n'est supprimée ni déplacée à cette
étape.

## Relations entre les tables

Un utilisateur est responsable de plusieurs sites. Un site est un lieu
d'installation, ou rucher, qui peut accueillir plusieurs ruches. Dans ce
premier modèle, chaque site a un seul responsable et chaque ruche appartient
à un seul site. Le responsable d'une ruche se retrouve donc via son site.

```mermaid
erDiagram
    utilisateurs ||--o{ sites : "est responsable de"
    sites ||--o{ ruches : "accueille"
    utilisateurs {
        bigint id PK
        text nom
        text email UK
        timestamptz cree_le
    }
    sites {
        bigint id PK
        text code UK
        text nom
        text pays
        float latitude
        float longitude
        bigint utilisateur_id FK
        timestamptz cree_le
    }
    ruches {
        text code PK
        bigint site_id FK
        text espece
        boolean actif
        text_array tags
        float latitude
        float longitude
        timestamptz cree_le
    }
```

## Comprendre les champs et les contraintes

| Élément | Rôle |
|---|---|
| `utilisateurs.id`, `sites.id` | Identifiants numériques créés automatiquement par PostgreSQL |
| `utilisateurs.email` | Adresse obligatoire et unique ; ce modèle ne met pas encore en place d'authentification |
| `sites.code` | Identifiant métier unique du site, par exemple `Kolda-03` |
| `sites.utilisateur_id` | Clé étrangère : doit désigner un utilisateur existant |
| `ruches.code` | Clé primaire métier de la ruche, par exemple `RU-0142` |
| `ruches.site_id` | Clé étrangère : doit désigner un site existant |
| `latitude`, `longitude` | Coordonnées du site ou de la ruche ; valeurs limitées aux plages géographiques valides |
| `ruches.tags` | Tableau de textes décrivant la ruche, par exemple `ombre` ou `maintenance` |
| `cree_le` | Date de création de la ligne, avec gestion du fuseau horaire |
| `document` | JSONB contenant l'objet normalisé et sa provenance, pour les imports contrôlés et l'audit |

`PRIMARY KEY` identifie une ligne sans ambiguïté. `UNIQUE` interdit les doublons
sur un champ. `NOT NULL` rend un champ obligatoire. `CHECK` contrôle une valeur.
Les clés étrangères garantissent les liens **dans PostgreSQL**. La suppression
d'un utilisateur ayant des sites ou d'un site ayant des ruches est refusée
pour éviter de laisser des lignes sans parent.

L'ordre du chargement est : **utilisateurs → sites → ruches**.

## Le lien avec MongoDB et Redis

Le code `RU-0142` doit garder la même signification partout :

- PostgreSQL : `ruches.code = 'RU-0142'`.
- MongoDB : mesures et inspections avec `ruche_id: "RU-0142"`.
- Redis : alertes faisant référence au même code de ruche.

PostgreSQL ne peut pas vérifier les références stockées dans MongoDB ou Redis.
Les futurs scripts et l'API devront vérifier que la ruche existe. Son code
doit être traité comme un identifiant stable.

Les coordonnées MongoDB d'origine sont au format `[longitude, latitude]`.
Les futurs scripts devront les placer dans les bonnes colonnes PostgreSQL.
La position du site décrit le rucher ; celle d'une ruche décrit son emplacement
plus précis au sein du site.

## Préparer l'environnement

Si `.env` existe déjà, conserver les identifiants actuels. Sinon, créer `.env`
à partir de `.env.example` et remplacer le mot de passe d'exemple avant le
premier démarrage. `.env` est exclu de Git.

```powershell
docker compose config --quiet
docker compose up -d postgres
```

Le fichier [001_schema.sql](../scripts/postgres/001_schema.sql) est monté en
lecture seule dans `/docker-entrypoint-initdb.d/`. L'API le rejoue également
au démarrage pour préparer les volumes déjà initialisés et ajouter les colonnes
JSONB nécessaires. Le chargement métier passe ensuite par les routes d'import.

- **Avec un volume PostgreSQL neuf**, l'image exécute automatiquement le SQL
  pendant sa première initialisation.
- **Avec un volume déjà initialisé**, cet automatisme ne se relance pas.
  Après le démarrage du conteneur, appliquer explicitement le schéma :

```powershell
docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 -f /docker-entrypoint-initdb.d/001_schema.sql'
```

Cette commande lit les identifiants dans l'environnement du conteneur.
Le script ne contient aucun `DROP` ni `DELETE` et peut être relancé sans
dupliquer les tables. `CREATE TABLE IF NOT EXISTS` ne modifie toutefois pas
une table préexistante : les évolutions sont ajoutées explicitement via
`ALTER TABLE ... ADD COLUMN IF NOT EXISTS`, comme la colonne `document`.

Il n'est pas nécessaire de supprimer les volumes pour appliquer cette étape.
Le service `chargement` appelle les nouveaux scripts après démarrage de l'API.

## Vérifier et explorer

Avec les valeurs d'exemple du `.env`, ouvrir une connexion TCP dans le conteneur :

```powershell
docker exec -it queenbee-postgres psql -h 127.0.0.1 -U queenbee -d queenbee -W
```

Saisir le mot de passe du `.env`, puis :

```sql
-- Lister les tables et examiner leurs colonnes et contraintes.
\dt
\d utilisateurs
\d sites
\d ruches

-- Les tables sont vides tant que le nouveau chargement n'est pas réalisé.
SELECT 'utilisateurs' AS table_nom, count(*) FROM utilisateurs
UNION ALL
SELECT 'sites', count(*) FROM sites
UNION ALL
SELECT 'ruches', count(*) FROM ruches;

-- Cette jointure montrera le responsable de chaque ruche après le chargement.
SELECT r.code, s.nom AS site, u.nom AS responsable
FROM ruches AS r
JOIN sites AS s ON s.id = r.site_id
JOIN utilisateurs AS u ON u.id = s.utilisateur_id;

\q
```

Depuis un outil installé sur l'ordinateur, utiliser `localhost:5433`.
Depuis un futur service Docker du même projet, utiliser `postgres:5432`.

Les collègues doivent fournir les fichiers conformes au contrat JSON.
Les scripts Python passent par l'API pour alimenter ces tables, puis MongoDB et Redis.
