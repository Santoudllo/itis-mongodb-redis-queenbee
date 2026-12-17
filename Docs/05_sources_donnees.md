# Sources des datasets — Sénégal, Cameroun et Côte d'Ivoire

## Pays et localités

| Pays | Localités utilisées |
|---|---|
| Sénégal | Dakar, Kolda |
| Cameroun | Ngaoundéré, Garoua |
| Côte d'Ivoire | Abidjan, Bouaké |

Les réponses du géocodage sont filtrées par les codes pays `SN`, `CM`, `CI`
et par l'identifiant GeoNames de la ville retenue. Les six sites sont des ruchers
**fictifs de TP**, positionnés au point représentatif de la ville.
Aucune localisation d'exploitation apicole réelle n'est revendiquée.

## Contenu préparé

| Fichier | Objets | Nature |
|---|---:|---|
| `dataset-utilisateurs.json` | 3 | Responsables fictifs, un par pays |
| `dataset-sites.json` | 6 | Ruchers fictifs, coordonnées de villes réelles |
| `dataset-ruches.json` | 30 | Ruches fictives, cinq par site |
| `dataset-mesures.json` | 3 696 | 2 016 valeurs météo de modèle et 1 680 valeurs simulées |
| `dataset-inspections.json` | 30 | Inspections entièrement fictives |
| `dataset-alertes.json` | 155 | Alertes calculées pour le TP |

Le jeu précédent a été remplacé dans les six fichiers et le manifeste.
Seuls les trois pays demandés sont représentés. Toutes les références des
mesures, inspections et alertes aboutissent à un site dans l'un de ces pays.

## Géographie et météo provenant d'API publiques

- [Géocodage Open-Meteo](https://open-meteo.com/en/docs/geocoding-api), fondé sur GeoNames :
  noms, coordonnées et pays des localités.
- [Archives météo Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) :
  température extérieure à 2 m et humidité relative à 2 m, modèle **ERA5**,
  du **21 au 27 mars 2025**, en UTC.
- Attribution : [Weather data by Open-Meteo.com](https://open-meteo.com/),
  ECMWF / Copernicus Climate Change Service pour ERA5, GeoNames pour les localités.
- [Licence des données API : CC BY 4.0](https://open-meteo.com/en/licence).

Chaque localité fournit 168 heures et deux variables, soit 336 valeurs.
Les valeurs des réponses API sont conservées sans transformation numérique
autre que leur conversion au format JSON commun. Les dates originales de 2025
sont conservées ; `collecte_le` indique la préparation/récupération locale.

**ERA5 est une réanalyse issue d'un modèle**. Ces valeurs portent
`nature: "modele"` et sont rattachées au site. Elles ne sont ni des relevés de
capteurs apicoles ni des températures à l'intérieur des ruches.
La grille ERA5 peut différer du point de ville demandé ; les deux coordonnées
sont conservées dans le manifeste. Aucune valeur météo manquante n'est inventée.

## Données fictives

Les trois utilisateurs, six ruchers, trente ruches et trente inspections
sont créés pour le TP. Les emails utilisent `example.org` et ne correspondent
à aucun contact fourni par la source. Une coordonnée de ville réelle ne rend
pas le rucher fictif réel.

Pour chaque ruche, 28 instants espacés de six heures comportent une température
intérieure et un poids simulés : 30 × 28 × 2 = 1 680 valeurs.
Leurs identifiants commencent par `SIM-` et leur provenance indique
`nature: "simulation"`. Les profils, états, notes, nombres de varroas,
dates et valeurs de capteurs internes sont des données de démonstration.

## Alertes et températures

Les profils actifs sont dans `config/temperature_profiles.json` :

- Extérieur : plage de contrôle de TP de −50 à 60 °C, seuil pédagogique de 35 °C.
- Intérieur simulé : plage de contrôle de TP de 0 à 60 °C, seuil pédagogique de 40 °C.

Ces limites servent à l'exercice et ne constituent pas une fiche technique de
capteur ou une recommandation biologique. Elles remplacent les profils du jeu précédent.

Les 155 alertes sont calculées sur les mesures dépassant leur seuil respectif.
Le message précise si la mesure vient de la météo ERA5 ou d'une simulation.
Il s'agit d'une **relecture historique de TP**, sans affirmation de danger actuel.
Les dates de création et d'expiration sont explicites ; la relance ne prolonge
pas la durée maximale de sept jours.

## Reproduire et vérifier

```powershell
python scripts/prepare_country_datasets.py
```

Le script réutilise les réponses mises en cache dans `data/sources/sn_cm_ci/`
ou interroge les API. Il vérifie chaque code pays et identifiant de ville,
prépare les six fichiers et conserve l'horodatage initial pour rendre une relance
reproductible. Il ne charge aucune base.

Le [manifeste](../data/datasets/manifest.json) fournit les URL exactes,
empreintes SHA-256, coordonnées de grille, origines et compteurs.
Les sources brutes sont ignorées par Git. Les fichiers préparés, eux, sont versionnables.

L'import des six fichiers, sa relance sans doublons et l'audit final ont réussi
dans des bases de test isolées, ensuite nettoyées. Les bases du projet n'ont pas
été alimentées par cette vérification. Les anciennes sources brutes de recherche
restent hors du chargement ; seul le jeu actuel de `data/datasets/` est importé.
