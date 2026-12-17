# Organisation du TP — de la collecte au contrôle des bases

Ce document traduit les consignes en composants à construire. Le
[premier livrable est la gouvernance des données](01_gouvernance_donnees.md).
Le dataset utilisateurs est confirmé ; les règles numériques de température
ne sont pas encore définies par le professeur.

## 1. Deux fonctions de vérification dans une même API FastAPI

Il n'est pas nécessaire de créer deux services HTTP indépendants. Une API sur
le port 8000 peut exposer deux groupes de routes, avec la même bibliothèque de
règles partagée entre validation, import et audit.

| Fonction | Routes proposées | Écriture dans les bases métier |
|---|---|---|
| Valider un lot soumis | `POST /validation/{dataset}` | Non |
| Importer un lot après avoir réexécuté tous les contrôles | `POST /imports/{dataset}` | Oui, uniquement si les contrôles passent |
| Auditer les données déjà présentes | `GET /verification/bases` | Non |
| Tester la disponibilité de l'API | `GET /health/live` | Non |
| Vérifier que les bases et leur structure sont prêtes | `GET /health/ready` | Non |

`dataset` prend une valeur explicite : `utilisateurs`, `sites`, `ruches`,
`mesures`, `inspections` ou `alertes`. Les modèles JSON seront documentés par
OpenAPI ; Swagger UI sera accessible sur `/docs` et la description sur
`/openapi.json`. Ces routes sont une cible de conception, pas des routes déjà disponibles.

Une réponse de validation expose les erreurs par objet et par champ, les doublons
identiques et les conflits. Une réponse d'import indique le nombre reçu, inséré,
ignoré et rejeté, la version des règles et l'identifiant du chargement. Un problème
de disponibilité ou de configuration doit produire un échec explicite, pas un succès vide.

Le fait d'exposer une route de validation ne suffit pas : **la route d'import
applique elle-même les règles avant toute écriture**. Une règle de plausibilité
requise mais absente bloque les mesures concernées. Les contrôles d'unicité
finaux sont aussi garantis par des contraintes ou index dans les bases.

L'audit retourne un état global et le détail par base : disponibilité, volumes,
anomalies, références orphelines et alertes expirées ou incohérentes. Il peut ainsi
repérer des données introduites manuellement sans prétendre empêcher un accès
direct effectué avec des identifiants administrateur.

## 2. Les nouveaux scripts

Les anciens scripts ne participent pas au nouveau chargement. Les noms ci-dessous
sont des fichiers **à créer**, pas des fichiers déjà présents.

| Script Python prévu | Responsabilité | Passage par FastAPI |
|---|---|---|
| `collect_datasets.py` | Collecter les réponses des API et préparer les JSON avec leur provenance | Pas d'écriture dans les bases |
| `import_to_postgres.py` | Soumettre utilisateurs, sites puis ruches | Routes d'import PostgreSQL |
| `import_to_mongo.py` | Soumettre mesures et inspections | Routes d'import MongoDB |
| `import_to_redis.py` | Soumettre des alertes justifiées par les données validées | Route d'import Redis |
| `load_data.py` | Orchestrer les trois imports, arrêter sur échec et demander l'audit final | Routes d'import puis d'audit |

Les scripts sont des clients HTTP. Les connexions aux bases et les écritures sont
centralisées dans FastAPI. Les alertes calculées utilisent des règles partagées
et versionnées ; l'API revérifie la référence et les conditions de déclenchement.

Les datasets comportent des identifiants stables pour rendre les imports
**idempotents** : relancer le même chargement ne crée pas de doublons et ne
modifie pas silencieusement un contenu contradictoire. Le rapport distingue un
objet déjà présent d'un objet nouvellement inséré.

## 3. Ordre de lancement avec Docker Compose

Objectif utilisateur : `docker compose up -d --build` démarre l'environnement et
déclenche le chargement des datasets préparés et vérifiables.

Organisation proposée : **quatre services permanents** (`postgres`, `mongodb`,
`redis`, `api`) et **un cinquième service Compose temporaire** (`chargement`)
qui exécute les scripts puis se termine avec un code de succès ou d'échec.

```mermaid
flowchart TD
    D[Démarrage Docker Compose] --> B[PostgreSQL, MongoDB et Redis prêts]
    B --> A[FastAPI prête à valider et à écrire]
    A --> C[Conteneur temporaire de chargement]
    C --> P[Import utilisateurs, sites puis ruches]
    P --> M[Import mesures et inspections]
    M --> R[Import alertes]
    R --> V[Audit final et rapport]
```

L'API doit démarrer **avant** les scripts qui l'appellent. Son état « prête »
signifie que les connexions et structures nécessaires sont utilisables, pas que
les données sont déjà chargées : attendre les données créerait une dépendance
circulaire. L'état du chargement reste distinct de l'état du processus API.

`depends_on` sans contrôle de santé ne garantit pas la disponibilité des bases.
Des contrôles de santé et des tentatives bornées seront prévus. La préparation
des tables et index est exécutée avant les imports ; pour PostgreSQL, le schéma
doit aussi être applicable à un volume déjà initialisé.

Au premier lancement, les données valides sont insérées. Aux lancements suivants,
le chargement peut être rejoué sans doublons. Un simple `docker compose restart`
des bases n'est pas un mécanisme d'actualisation des données externes.

La collecte en ligne et le chargement sont séparés : un jeu préparé, versionné et
traçable permet de travailler même sans réseau. Il ne faut pas remplacer
silencieusement une API indisponible par des données inventées. Une commande
d'actualisation explicite récupérera de nouvelles données avant un nouvel import.

En cas d'erreur, le conteneur de chargement échoue et produit un rapport ; Docker
ne doit pas annoncer « données chargées » sur la seule base de conteneurs `Up`.
Il n'existe pas de transaction unique couvrant les trois bases. Les lots déjà
validés et insérés restent identifiés dans le rapport, et la relance reprend sans
les dupliquer. Une alerte expirée ne doit pas être recréée par le simple rejeu
d'un ancien dataset.

## 4. Plan de réalisation et répartition pédagogique

| Ordre | Travail | Accompagnement | Critère de fin |
|---|---|---|---|
| 1 | Gouvernance et organisation | Documentation préparée ensemble | Finalités, sources, formats, destinations et conservation explicites |
| 2 | Contrats des datasets et règles de validation | Je propose les modèles, tu examines des exemples acceptés et refusés | Types, provenance, identifiants et profils de température définis |
| 3 | Première route FastAPI de validation des mesures | Une route expliquée ensemble, puis tu complètes les contrôles | Une erreur empêche l'import ; une anomalie plausible peut produire une alerte |
| 4 | Imports PostgreSQL, MongoDB et Redis | Je prépare les accès et les scripts, tu les testes | Références valides et relance sans doublons |
| 5 | Audit après stockage | Tu construis les routes avec mon accompagnement | Rapport fiable par base, sans modification des données |
| 6 | Automatisation Docker | Je prépare l'orchestration, tu testes un lancement complet | Chargement tracé, réussite et échec observables |
| 7 | Documentation finale | Tu décris les routes, je vérifie le README et les exemples | Installation, sources, `/docs`, formats et erreurs documentés |

La documentation de l'API devra inclure les corps de requête, unités, contrôles,
exemples de succès et de refus, codes HTTP, gestion des doublons et disponibilité
des bases. Le README expliquera aussi comment vérifier la fin effective du
chargement et comment actualiser les datasets.

## 5. Vérifications prévues

- Température non numérique, unité inconnue, valeur hors plage documentée :
  refus et absence d'insertion du lot concerné.
- Température inhabituelle mais plausible : conservation et éventuelle alerte,
  selon une règle métier explicitement configurée.
- Mesure ou inspection faisant référence à une ruche inexistante : refus.
- Même fichier importé deux fois : mêmes données finales, doublons ignorés et
  rapport explicite ; contenu différent sous le même identifiant : conflit.
- Base nécessaire au contrôle indisponible : échec explicite, sans contournement.
- Donnée volontairement incohérente déjà stockée : anomalie visible dans l'audit,
  sans correction automatique.
- Démarrage avec volumes neufs et relance avec volumes existants : même schéma
  exploitable et absence de doublons.
- Expiration Redis et purge : respect des durées configurées sans réactivation
  d'anciens événements lors d'une relance.

## 6. État réel du projet

Déjà préparés : trois services de bases, `.env`, modèle PostgreSQL
`utilisateurs → sites → ruches`, script SQL de création et documentation associée.

À construire : contrats de données, profils de température, datasets du nouveau
TP, nouveaux scripts Python, FastAPI, imports contrôlés, audit, purges et service
de chargement automatique. Les fichiers JSON historiques ne sont pas encore
conformes au futur contrat de provenance et ne doivent pas être chargés
automatiquement par les anciens scripts.
