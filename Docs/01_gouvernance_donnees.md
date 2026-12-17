# Gouvernance des données — QueenBee

Version de travail du 17 décembre 2026. **Premier document du nouveau TP.**
Les choix techniques ci-dessous organisent le travail ; ils ne décrivent pas
une API ou un chargement déjà implémentés. Les durées de conservation sont
des propositions pédagogiques. Les seuils de température restent à définir.

## 1. Pourquoi collecter les données ?

QueenBee vise le suivi de ruchers en Afrique. Les exemples actuels concernent
Kolda, Dakar et Abidjan. Un site est un lieu regroupant plusieurs ruches.

| Données | Finalité | Destination |
|---|---|---|
| Utilisateurs | Identifier les responsables des sites | PostgreSQL |
| Sites | Localiser les ruchers et leur responsable | PostgreSQL |
| Ruches | Décrire les ruches et leur rattachement à un site | PostgreSQL |
| Mesures | Suivre les valeurs des capteurs et le contexte météo extérieur | MongoDB |
| Inspections | Conserver les observations réalisées sur les ruches | MongoDB |
| Alertes | Signaler une situation détectée à partir de données vérifiées | Redis |

On collecte uniquement les champs nécessaires au TP. Les utilisateurs de
démonstration seront fictifs et identifiés comme tels. Les datasets ne
contiendront ni mots de passe ni secrets de connexion.

## 2. Comment collecter les données ?

Trois origines sont distinguées :

1. **API externes** : récupération des coordonnées et de la météo des sites.
2. **Données métier** : futurs capteurs et formulaires d'inspection.
3. **Démonstration** : utilisateurs, ruches, inspections et mesures simulées
   lorsque des données réelles ne sont pas disponibles.

Pour les sites africains, la recherche de lieux peut utiliser le
[géocodage Open-Meteo](https://open-meteo.com/en/docs/geocoding-api).
Le choix du lieu doit tenir compte du pays et de ses coordonnées, pas seulement
du nom de la ville. L'API française des communes ne couvre pas ce besoin.

La [documentation météo Open-Meteo](https://open-meteo.com/en/docs) décrit
des séries calculées par des modèles et accessibles par latitude/longitude.
Elles servent au **contexte extérieur du site** : ce ne sont pas des relevés
d'un capteur dans la ruche. Une prévision ne doit pas être présentée comme une
observation réelle, même lorsque son horodatage est passé.

Chaque source doit être accompagnée de son URL, de sa date de récupération,
de sa nature (simulation, observation, prévision ou donnée issue d'un modèle),
de ses unités et des conditions d'utilisation relevées lors de son intégration.
Les alertes sont produites par une règle documentée ou fournies comme exemples
explicitement simulés ; elles ne sont pas inventées comme des événements réels.

## 3. Quels formats et quels datasets ?

Format de travail : **JSON encodé en UTF-8**. Chaque dataset contient un tableau
d'objets. Les dates sont en ISO 8601 avec fuseau, normalisées en UTC (`Z`).
Les valeurs numériques sont des nombres JSON, les booléens `true` ou `false`.
Les unités communes sont : température en °C, humidité relative en %, poids en kg.
Les coordonnées sont nommées `latitude` et `longitude` pour éviter leur inversion.

Organisation cible, à créer à l'étape des scripts :

```text
data/
  sources/                         # Réponses brutes, avant validation
  datasets/
    manifest.json                  # Version, origines, unités, dates, empreintes
    dataset-utilisateurs.json
    dataset-sites.json
    dataset-ruches.json
    dataset-mesures.json
    dataset-inspections.json
    dataset-alertes.json
  rejets/                          # Rapports de rejet et motifs, hors des bases métier
```

Le dataset « utilisation » désigne bien les **utilisateurs**. Les fichiers sites
et ruches complètent ce référentiel nécessaire à PostgreSQL. Il y a donc quatre
familles métier (référentiel, mesures, inspections, alertes), réparties en six fichiers.

Le manifeste identifie les sources et la version du format. Chaque objet garde
un identifiant stable et une référence à sa source. Une mesure précise aussi
sa nature, son unité et son type : température intérieure, température extérieure,
humidité, poids, etc. Les champs exacts seront fixés dans les modèles FastAPI.

## 4. Où envoyer les données et où les stocker ?

```mermaid
flowchart LR
    S[API externes et données de démonstration] --> F[Fichiers JSON et provenance]
    F --> I[Nouveaux scripts Python]
    I --> V[FastAPI : validation obligatoire]
    V -->|Référentiel valide| P[(PostgreSQL)]
    V -->|Mesures et inspections valides| M[(MongoDB)]
    V -->|Alertes valides| R[(Redis)]
    V -->|Erreur| J[Rapport de rejet hors des bases métier]
    P --> A[FastAPI : audit après stockage]
    M --> A
    R --> A
```

Les scripts soumettent les données à FastAPI. **Seule l'API écrit les données
métier après vérification** ; les scripts ne disposent pas d'un chemin d'import
direct contournant ses règles. Le SQL de création des tables et des index reste
une étape technique de préparation, sans insertion de données métier.

Une route de validation seule ne stocke rien. Une route d'import réexécute les
contrôles sur le contenu reçu, puis écrit : un résultat de validation antérieur
ne constitue pas une autorisation réutilisable pour un autre contenu.

## 5. Quelles vérifications avant insertion ?

| Contrôle | Règle prévue | Traitement |
|---|---|---|
| Structure | Champs obligatoires, types et version connus | Refuser un objet incomplet ou incompatible |
| Valeurs | Nombres finis ; humidité entre 0 et 100 ; poids non négatif ; coordonnées valides | Refuser les valeurs invalides |
| Dates | Date lisible et fuseau explicite ; nature observation/prévision/simulation connue | Refuser les incohérences ; règles temporelles adaptées à la nature |
| Références | Site, utilisateur et ruche doivent exister dans le référentiel pertinent | Refuser les références inconnues |
| Provenance | Source, nature et unités identifiables | Refuser une mesure dont le sens n'est pas établi |
| Doublons | Identifiant stable et contenu comparés dans le fichier et dans la base | Ignorer un doublon identique ; signaler un contenu contradictoire |
| Température | Type, unité, source et limites de plausibilité connues | Appliquer les règles détaillées ci-dessous |
| Alertes | Règle, référence à la donnée déclenchante, gravité et expiration cohérentes | Refuser une alerte sans justification vérifiable |

Un lot est vérifié avant son insertion. Un lot contenant une erreur bloquante
est rejeté avec le détail des erreurs ; il ne doit pas être déclaré chargé.
Un doublon strictement identique peut être ignoré sans être une erreur bloquante.
Une base indisponible ne doit jamais être interprétée comme « aucun doublon ».

### Températures : validité et alerte sont deux décisions différentes

Le professeur n'a pas fourni de seuils. **Il n'y a pas de seuil universel choisi
uniquement parce que le projet concerne l'Afrique.** Les paramètres dépendent
du type de mesure, de la plage du capteur ou du modèle fournisseur et, pour les
règles métier, du site et de son contexte.

- Vérifier que la température est numérique, finie et exprimée en °C après
  une éventuelle conversion documentée. Ne jamais supposer qu'un nombre sans
  unité est en Celsius.
- Pour un capteur, utiliser sa plage de fonctionnement documentée comme base
  des limites de plausibilité. Pour une source météo, documenter son contrat.
- Définir séparément les seuils métier qui déclenchent une alerte. Une valeur
  inhabituelle mais plausible est conservée et peut produire une alerte.
- Une valeur impossible, une unité inconnue ou une confusion entre température
  intérieure et extérieure empêche l'import du lot concerné.
- Une comparaison n'a de sens qu'entre valeurs compatibles : même type de mesure,
  lieux et périodes comparables. L'égalité avec une API météo n'est pas une preuve
  de validité d'un capteur ; la météo extérieure ne remplace pas le capteur interne.
- Une variation brusque peut être signalée pour examen ; sa règle doit être
  documentée avant d'être utilisée comme motif de rejet.

Les limites de plausibilité et seuils d'alerte seront configurables et versionnés.
Tant qu'une règle de plausibilité requise manque pour un type de température,
l'import de ce type reste bloqué avec un motif explicite. Aucun seuil scientifique
ne doit être inventé silencieusement pour débloquer le chargement.

### Identifiants et doublons

- Utilisateurs : identifiant stable ; adresse email normalisée pour la comparaison.
- Sites et ruches : codes métier stables et uniques. `ruches.code` est la valeur
  de `ruche_id` dans les données liées à une ruche.
- Mesures : identifiant déterministe fondé sur la source, le sujet (site ou ruche),
  le capteur ou la série, l'instant UTC, le type et la nature de la donnée.
- Inspections : identifiant d'inspection stable ; une date seule ne suffit pas.
- Alertes : identifiant déterministe lié à la donnée déclenchante et à la version
  de la règle, afin qu'une relance ne crée pas une seconde alerte identique.

Les contraintes et index uniques dans les bases complètent le contrôle applicatif
pour éviter les doublons en cas de requêtes simultanées. Un conflit d'identifiant
avec un contenu différent est signalé, sans écrasement silencieux.

## 6. Comment vérifier les données déjà stockées ?

Une seconde fonction de FastAPI réalise un **audit en lecture seule** :

- Disponibilité des bases et comptage des données réellement présentes.
- Contrôle des types, unités, sources, dates et limites de plausibilité.
- Détection des doublons et des références à des sites ou ruches inexistants.
- Contrôle des alertes Redis, de leur expiration et de leur justification.
- Comparaison avec le rapport d'import, en distinguant insertions, doublons
  ignorés, rejets, données déjà présentes et expirations prévues.

Cet audit ne remplace pas les vérifications avant insertion. Il signale les
anomalies sans corriger ni supprimer automatiquement les données. Les anciennes
données du projet seront contrôlées avant toute réutilisation ; aucun nettoyage
des anciennes bases n'est déclenché par ce document.

## 7. Jusqu'à quand garder les données ?

Proposition pour le TP, à configurer avant la mise en service des purges :

| Données | Conservation proposée | Fin de conservation |
|---|---|---|
| Réponses brutes des API | 30 jours après collecte, au plus tard à la fin du TP | Purge des fichiers bruts |
| Rapports de rejet | 7 jours après le contrôle, au plus tard à la fin du TP | Purge des rapports détaillés |
| Mesures MongoDB | 90 jours après collecte, au plus tard à la fin du TP | Purge programmée et vérifiable |
| Inspections, utilisateurs, sites et ruches de démonstration | Jusqu'à la fin du TP | Suppression cohérente des données et de leurs copies |
| Alertes Redis de démonstration | 7 jours maximum après création, au plus tard à la fin du TP | Expiration par TTL et nettoyage de fin de TP |
| Rapports d'import et d'audit | Jusqu'à la fin du TP, sans secrets ni données personnelles inutiles | Suppression des rapports |

Une date de fin de TP doit être renseignée ; aucun calendrier de purge n'est
encore actif. Les exports et sauvegardes éventuels suivent les mêmes échéances.
Les rapports conservent de préférence l'identifiant et le motif du rejet plutôt
qu'une copie complète des informations utilisateur.

Un redémarrage ne doit pas prolonger artificiellement la durée de conservation
ni faire réapparaître une alerte expirée. Les suppressions du référentiel doivent
être coordonnées avec les références MongoDB et Redis. Redis contient ici des
alertes pédagogiques, pas un dispositif de sécurité opérationnel.

## 8. Responsabilités et décisions restantes

L'équipe du TP maintient les sources, les règles de validation, les formats et
la documentation. L'API applique ces règles et produit les motifs de refus ; les
scripts assurent une collecte reproductible et rendent compte des chargements.

À préciser pendant les prochaines étapes : sources exactes et conditions
d'utilisation, schémas JSON, profils de température et seuils d'alerte, date de fin
du TP et durées retenues. Ces points sont visibles dans ce document ; ils ne sont
pas considérés comme déjà validés ou implémentés.

Voir ensuite [l'organisation technique et le plan de réalisation](02_organisation_tp.md)
et [le schéma PostgreSQL déjà préparé](postgresql.md).
