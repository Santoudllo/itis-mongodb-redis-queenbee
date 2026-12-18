# Rapport de performance des index — QueenBee (J1-07)

## Requête testée (`measures`)
```javascript
db.measures.find({ ruche_id: "RU-001" }).sort({ date: -1 }).limit(10).explain("executionStats")
```

## Comparaison avant / après l'index `{ ruche_id: 1, date: -1 }`

| Métrique | Avant (sans index) | Après (`{ ruche_id: 1, date: -1 }`) |
| :--- | :--- | :--- |
| **Stage** | `COLLSCAN` | `FETCH` ← `IXSCAN` (`ruche_id_1_date_-1`) |
| **Documents examinés (`totalDocsExamined`)** | `115 210` | `10` |
| **Documents retournés (`nReturned`)** | `10` | `10` |
| **Temps d'exécution (`executionTimeMillis`)** | `108 ms` | `10 ms` |

## Interprétation
Sans index, MongoDB parcourt l'intégralité de la collection `measures` (`COLLSCAN`, 115 210 documents) pour isoler `RU-001` puis trier les résultats. L'index composé `{ ruche_id: 1, date: -1 }` respecte la règle **ESR** (*Equality* sur `ruche_id`, *Sort* sur `date`), ce qui ramène les documents examinés exactement au `limit(10)` et divise le temps d'exécution par ~10,8.

## Index spécialisés ajoutés
* **Géospatial (`2dsphere`)** sur `hives.position` (`position_2dsphere`) — validé par `$near` (rayon de 5 km autour de `[-14.95, 12.88]`), retourne notamment `RU-0142` (`Kolda-03`), `RU-208` (`Kolda-01`), `RU-232` (`Kolda-01`).
* **Texte (`text`)** sur `inspections.observations.texte` (`observations.texte_text`) — validé par `$text: { $search: "frelon" }`, retourne `RU-0142` (`etat: "bon"`).
