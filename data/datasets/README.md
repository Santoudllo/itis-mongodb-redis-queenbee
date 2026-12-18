# Datasets — Sénégal, Cameroun et Côte d'Ivoire

Les six JSON concernent uniquement ces trois pays : Dakar et Kolda, Ngaoundéré
et Garoua, Abidjan et Bouaké.

Les localités proviennent de GeoNames via Open-Meteo. La température extérieure
et l'humidité sont des données de modèle ERA5. Les utilisateurs, ruchers,
ruches, inspections, poids et températures intérieures sont fictifs et signalés
dans leur provenance. Les alertes sont calculées pour le TP.

[Sources, limites et compteurs](../../Docs/05_sources_donnees.md) —
[Manifeste](manifest.json) —
[Gouvernance](../../Docs/01_gouvernance_donnees.md).

Attribution : [Weather data by Open-Meteo.com](https://open-meteo.com/),
ECMWF/Copernicus C3S (ERA5), GeoNames (géographie).
[Données API sous CC BY 4.0](https://open-meteo.com/en/licence).
Les adaptations consistent en une sélection de lieux, de dates et de variables,
et une conversion au contrat JSON du TP.

Le service Docker `chargement` lit ces fichiers. Aucun ancien jeu d'un autre
pays n'est utilisé par ce dossier.
