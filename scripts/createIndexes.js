
// Protection contre les doublons dans MongoDB

// Une inspection par ruche et par date
db.inspections.createIndex(
    { ruche_id: 1, date: 1 },
    {
        unique: true,
        name: "unique_inspection_ruche_date"
    }
);

// Une mesure par ruche et par date
db.measures.createIndex(
    { ruche_id: 1, date: 1 },
    {
        unique: true,
        name: "unique_measure_ruche_date"
    }
);

print("Protection contre les doublons activée !");

