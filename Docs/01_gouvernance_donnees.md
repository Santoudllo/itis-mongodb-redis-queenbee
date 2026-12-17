# Gouvernance des données — QueenBee

## Pourquoi collecter les données ?

Identifier les responsables, localiser les ruches, suivre leur état et signaler les anomalies.

## Comment les collecter ?

Les fichiers concernent uniquement le Sénégal, le Cameroun et la Côte d’Ivoire. Ils combinent des données d’API publiques et des simulations de TP. FastAPI les vérifie avant insertion.

## Données réelles et fictives

- **Géographie réelle** : villes et coordonnées des trois pays, fournies par GeoNames via Open-Meteo.
- **Météo de modèle** : températures extérieures et humidité ERA5, signalées comme telles.
- **Fictives** : utilisateurs, ruchers, ruches, inspections, températures intérieures et poids, avec une provenance explicite.
- **Calculées** : alertes de TP sur les températures ; aucun danger actuel n’est affirmé.

Les positions sont celles des villes, pas des GPS de ruchers réels. Voir [les sources et limites](05_sources_donnees.md).

## Quel format ?

JSON UTF-8, avec une source identifiable, des dates UTC et des unités explicites.

## Où les stocker ?

- **PostgreSQL** : utilisateurs, sites et ruches.
- **MongoDB** : mesures et inspections.
- **Redis** : alertes.

## Combien de temps les garder ?

- **Mesures** : 90 jours après collecte par défaut.
- **Alertes** : jusqu’à leur expiration, au maximum 7 jours après création par défaut.
- **Autres données** : jusqu’à la fin du TP, durée proposée.

Les durées des mesures et alertes sont configurables. La suppression de fin de TP reste à organiser.
