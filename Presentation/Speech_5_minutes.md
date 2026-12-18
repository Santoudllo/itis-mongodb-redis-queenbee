# QueenBee — discours de 5 minutes

Version en 6 slides. Répartition proposée pour 3 intervenants. Les durées incluent les transitions et une courte démonstration déjà préparée.

## Slide 1 — Contexte et question fil rouge

0:00–0:30 — Intervenant 1

Bonjour à tous. QueenBee est notre projet de suivi apicole dans le scénario BeeAfrica, au Sénégal, en Côte d’Ivoire et au Cameroun. Le scénario vise 400 ruches. Notre jeu de TP en contient trente. Nous répartissons les rôles : PostgreSQL conserve les relations métier, MongoDB les mesures et inspections, et Redis les alertes temporaires. FastAPI contrôle les imports.

## Slide 2 — MongoDB : modèle, index et sécurité API

0:30–1:30 — Intervenant 2

Dans MongoDB 7, nous stockons les inspections avec leurs observations imbriquées, comme l’état, les notes et les photos. Chaque mesure possède un sujet, un type, une valeur, une unité et une date. L’index des mesures porte sur sujet_id puis date décroissante. Celui des inspections porte sur ruche_id puis date décroissante. Une clé métier unique aide à empêcher les doublons. Côté API, Pydantic impose un contrat et refuse les champs supplémentaires. Le serveur construit les filtres à partir des valeurs validées, sans accepter de filtre MongoDB libre. Deux refus HTTP 422 sont vérifiés : un opérateur $ne dans l’identifiant d’un document autrement valide, et la consultation de system.profile. Un Enum limite les datasets accessibles.

## Slide 3 — PostgreSQL : le référentiel métier

1:30–2:15 — Intervenant 1

PostgreSQL contient trois tables : utilisateurs, sites et ruches. Un utilisateur peut gérer plusieurs sites, et chaque site possède plusieurs ruches. Les clés étrangères imposent ces relations : une ruche doit appartenir à un site connu. Les contraintes d’unicité protègent les identifiants. Le jeu chargé contient trois responsables fictifs, six sites et trente ruches. Les scripts importent donc les utilisateurs avant les sites, puis les ruches. L’API peut ensuite vérifier qu’une mesure ou une inspection désigne une entité existante, même si ce document est conservé dans MongoDB.

## Slide 4 — Redis : alertes et expiration

2:15–3:00 — Intervenant 3

Redis stocke temporairement les alertes issues des mesures. Chaque alerte possède deux clés : une par identifiant et une par événement pour repérer les doublons. Les 155 alertes occupent donc 310 clés. Attention, DBSIZE compte toutes les clés de Redis : aujourd’hui, il affiche 322. Les deux clés d’une alerte ont la même expiration absolue, au maximum sept jours après sa création. Nous pouvons le montrer avec GET et TTL sur une vraie clé encore présente. Le projet n’implémente pas encore de cache ni de limitation des requêtes.

## Slide 5 — Chargement Docker et qualité des données

3:00–4:00 — Intervenant 2

Au lancement de Docker Compose, les trois bases passent leurs contrôles de disponibilité. L’API prépare ensuite les tables et les index. Le service temporaire chargement lit les six fichiers JSON et appelle les imports FastAPI dans l’ordre des dépendances. Avant d’écrire, l’API contrôle le format, les unités, les dates, les références et les températures. Une température extérieure de 70 degrés provoque le refus du lot. Un doublon identique ne crée pas de nouvelle donnée. Un identifiant réutilisé avec un contenu différent produit un conflit. Nous distinguons aussi l’origine des données : géographie réelle, météo de modèle ERA5 et simulations apicoles. Chaque objet conserve sa provenance. Les seuils restent pédagogiques et configurables.

## Slide 6 — Résultats et démonstration

4:00–5:00 — Intervenant 3

Pour terminer, les quatre services permanents sont sains et l’audit indique zéro erreur selon nos contrôles. Nous avons notamment 3 696 mesures, trente inspections et 155 alertes. Nous pouvons montrer Swagger à l’adresse localhost, port 8000, slash docs, puis les deux refus de sécurité déjà vérifiés. Le script de démonstration utilise un document complet pour isoler l’erreur liée à l’opérateur $ne. Il vérifie aussi le refus d’une température hors plage et consulte l’audit, sans importer de données. Le projet montre une chaîne de chargement contrôlée et documentée. Pour une utilisation de terrain, il resterait à brancher de vrais capteurs et à faire valider les seuils.

## Préparation de la démonstration

Depuis la racine du projet, après le démarrage des services :

```text
docker compose ps
python Presentation/demo_securite.py
```

Le script vérifie la disponibilité, les deux refus HTTP 422 et le refus métier dʼune température hors plage. Il utilise un document complet du dataset pour isoler chaque cause de rejet. Il ne fait aucun import. Il affiche aussi le bilan de lʼaudit courant.

Pour Redis :

```text
docker exec queenbee-redis redis-cli PING
docker exec queenbee-redis redis-cli DBSIZE
docker exec queenbee-redis redis-cli --scan --pattern "queenbee:alerte:id:*"
```

Copier une vraie clé complète encore présente puis exécuter GET et TTL avec son nom. Un TTL positif donne les secondes restantes. Le nom littéral <KEY> nʼexiste pas et renvoie TTL -2.

Pour prouver la relance sans doublons, préparer le rapport de `docker compose run --rm chargement` avec les mêmes fichiers et identifiants. Cette relance nʼest pas exécutée par le script de démonstration.

## Précisions sur le texte reçu

- Les 25 coopératives, 8 sites et 400 ruches représentent le scénario cible fourni, distinct du jeu de TP actuellement chargé.
- Lʼindex des mesures du TP porte sur sujet_id et date. Lʼindex ruche_id/date concerne les inspections. Lʼinstallation actuelle ne contient pas lʼindex géospatial 2dsphere annoncé dans le texte reçu.
- Une mesure contient sujet_type, sujet_id, type, valeur, unite et date, ainsi que lʼidentifiant, le capteur et la provenance. Les valeurs de température, dʼhumidité et de poids sont des documents distincts.
- Redis stocke les alertes temporaires. Le code actuel nʼimplémente pas de cache dʼAPI ni de limitation des requêtes.
- Lʼexemple curl reçu omet des champs obligatoires. Son HTTP 422 ne permet donc pas, à lui seul, de prouver que le rejet vient de lʼopérateur $ne. Le script conserve un document complet, validé dʼabord, puis modifie uniquement id.
- Le 18/12/2026, Redis contient 322 clés au total, dont 155 clés dʼidentifiant dʼalerte et 155 clés dʼévénement. Les anciennes captures affichant 310 restent des preuves de lʼétat au moment de la capture.

Les sources détaillées et les précisions techniques figurent aussi dans les notes PowerPoint de chaque slide. Les résultats décrivent lʼétat vérifié au 18 décembre 2026 à 09:39 UTC et peuvent évoluer avec les imports et expirations.
