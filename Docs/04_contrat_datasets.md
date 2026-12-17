# Contrat JSON à transmettre aux collègues

Les collègues préparent les données et leur provenance. Ce projet fournit
l'API de contrôle et les scripts qui envoient les fichiers vers les bonnes bases.
Aucune récupération en ligne n'est déclenchée ici.

## 1. Fichiers à fournir

Déposer les **six fichiers** dans `data/datasets/` :

| Fichier | Destination | Ordre |
|---|---|---|
| `dataset-utilisateurs.json` | PostgreSQL, table `utilisateurs` | 1 |
| `dataset-sites.json` | PostgreSQL, table `sites` | 2 |
| `dataset-ruches.json` | PostgreSQL, table `ruches` | 3 |
| `dataset-mesures.json` | MongoDB `queenbee_tp`, collection `mesures` | 4 |
| `dataset-inspections.json` | MongoDB `queenbee_tp`, collection `inspections` | 5 |
| `dataset-alertes.json` | Redis, préfixe `queenbee:alerte:` | 6 |

Chaque fichier est un tableau JSON UTF-8 : `[{...}, {...}]`. Un tableau vide
`[]` exprime explicitement l'absence de données de cette famille. Un fichier
absent, un CSV ou un JSON mal formé provoque un échec avant le premier import.

Les [schémas JSON exportés](contrats/) décrivent chaque fichier ; les mêmes
modèles sont affichés sur `http://localhost:8000/docs`.

## 2. Provenance obligatoire dans chaque objet

```json
{
  "provenance": {
    "source": "nom-ou-url-de-la-source",
    "nature": "simulation",
    "collecte_le": "2026-12-17T09:00:00Z"
  }
}
```

`nature` vaut `simulation`, `observation`, `prevision` ou `modele`.
La météo calculée par un fournisseur ne doit pas être présentée comme une
observation de capteur interne. La collecte ne peut pas être future.
Les dates portent un fuseau et sont normalisées en UTC à la milliseconde
pour correspondre à la précision BSON. Les champs inconnus sont refusés.

## 3. Champs de chaque dataset

La provenance ci-dessus s'ajoute à chaque ligne du tableau.

| Dataset | Champs |
|---|---|
| Utilisateurs | `nom`, `email` |
| Sites | `code`, `nom`, `pays`, `latitude`, `longitude`, `responsable_email` |
| Ruches | `code`, `site_code`, `latitude`, `longitude` ; facultatifs : `espece`, `actif`, `tags` |
| Mesures | `id`, `sujet_type`, `sujet_id`, `capteur_id`, `type`, `valeur`, `unite`, `date` |
| Inspections | `id`, `ruche_id`, `date`, `etat`, `observations` |
| Alertes | `id`, `mesure_id`, `regle`, `version_regle`, `gravite`, `message`, `date_creation`, `expire_le` |

Les identifiants sont stables, de 1 à 128 caractères : lettres non accentuées,
chiffres, `_`, `-`, `.` et `:` ; le premier caractère est une lettre ou un chiffre.
Les emails sont vérifiés et normalisés en minuscules.

Les sites référencent le responsable par son email ; les ruches référencent leur
site par son code. Les identifiants numériques SQL sont générés par la base :
il n'est pas nécessaire que les collègues connaissent ces identifiants.

Une mesure contient **une seule grandeur**. Types et unités :

| `type` | `unite` | Sujet |
|---|---|---|
| `temperature_interieure` | `C` | `ruche` |
| `temperature_exterieure` | `C` | `site` ou `ruche` selon le capteur |
| `humidite` | `%` | `site` ou `ruche` |
| `poids` | `kg` | `site` ou `ruche` |

`sujet_id` contient le code du site ou de la ruche. Les mesures météo d'un lieu
doivent désigner ce site, sans être dupliquées artificiellement pour chaque ruche.
`capteur_id` peut aussi identifier une série météo. Les nombres doivent être
des nombres JSON finis : ni chaînes, ni booléens, ni NaN/Infinity.
L'humidité appartient à [0, 100], le poids est non négatif et les coordonnées
doivent respecter les plages géographiques.

Une inspection utilise `etat` parmi `bon`, `surveillance`, `critique`.
Elle comporte au moins une observation :
`type`, puis éventuellement `texte`, `etat`, `niveau` non négatif et `photos`
(tableau de textes). L'identifiant d'inspection est obligatoire : une date seule
ne permet pas de reconnaître un doublon.

Les premiers types d'alertes pris en charge sont `temperature_haute` et
`temperature_basse`. Ils référencent une mesure déjà validée. La gravité vaut
`information`, `avertissement` ou `critique`.

## 4. Configurer les températures avant le chargement

`config/temperature_profiles.json` est volontairement vide au départ :
**aucune plage scientifique n'est inventée pour les données reçues**.
Une mesure de température sans profil correspondant est refusée avant insertion.
Les mesures de poids et d'humidité n'ont pas besoin de ces profils.

Le fichier accepte les clés `temperature_interieure` et
`temperature_exterieure`. Chaque profil contient :

- `min_c`, `max_c` : limites de plausibilité justifiées par la source ou le capteur.
- `alerte_basse_c`, `alerte_haute_c` : seuils d'alerte facultatifs.
- `version` : version stable de la règle.
- `justification` : origine des limites ou mention explicite de simulation.

Un fichier d'exemple est fourni dans
[temperature_profiles.exemple.json](../config/temperature_profiles.exemple.json).
Ses valeurs servent uniquement à des simulations pédagogiques. Pour travailler
sur des jeux fictifs compatibles, on peut le copier dans le fichier actif :

```powershell
Copy-Item config/temperature_profiles.exemple.json config/temperature_profiles.json
```

Pour des données réelles, remplacer les valeurs par des limites documentées.
L'API relit le fichier monté à chaque contrôle : pas de reconstruction nécessaire.
Les profils réellement actifs sont visibles sur `GET /configuration/regles`.

Une température hors plage est refusée. Une température plausible mais au-delà
d'un seuil d'alerte est conservée. L'import d'une alerte vérifie réellement la
mesure, le franchissement strict du seuil et la `version_regle`.
Il n'exige pas l'égalité entre météo extérieure et température interne.

## 5. Doublons, dates et expiration

Un identifiant déjà présent avec exactement le même contenu est ignoré.
Un contenu différent sous le même identifiant produit HTTP 409, sans écrasement.
Changer uniquement l'identifiant ne permet pas de dupliquer une mesure :
l'événement est aussi identifié par source, nature, sujet, capteur, type et date.

Les alertes sont dédoublonnées par identifiant et par événement
(mesure, règle, version). L'API ne génère pas automatiquement les alertes :
les collègues fournissent le fichier, et l'API vérifie leur justification.

Les observations datées dans le futur sont refusées, avec une tolérance d'horloge
de cinq minutes. Les simulations et prévisions peuvent avoir une date de valeur
future, mais pas une date de collecte future.

Une alerte doit expirer après sa création et au plus tard après `ALERT_MAX_DAYS`
(7 jours par défaut). Sa date d'expiration est absolue : une relance ne prolonge
pas son TTL. Une alerte déjà expirée est comptée dans `expires`, sans être insérée.
Les mesures dont la conservation est déjà écoulée sont également ignorées.

## 6. Échanger le contrat et le vérifier

Les collègues peuvent comparer leurs fichiers aux exemples et aux schémas JSON,
ou soumettre un lot à `POST /validation/<dataset>` dans Swagger.
La validation ne stocke rien. Les références doivent déjà avoir été importées
dans PostgreSQL pour que les contrôles métier passent.

L'import réexécute les mêmes contrôles. Les scripts découpent les fichiers en
lots de 500 objets, dans la limite de `MAX_BATCH_SIZE` (1000 par défaut).
Le chargement s'arrête sur le premier lot refusé et conserve un rapport dans
`data/rejets/`. Les lots antérieurs restent présents ; une relance ne les duplique pas.

Pour régénérer les schémas après une évolution du contrat :

```powershell
docker compose run --rm --no-deps -v ./Docs/contrats:/out api python scripts/export_schemas.py --output-dir /out
```

L'audit complet se consulte avec `GET /verification/bases`, et les documents
avec `GET /donnees/{dataset}?offset=0&limit=100`.
