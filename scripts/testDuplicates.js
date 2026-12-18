
const result = db.measures.insertOne({
    ruche_id: "RU-0142",
    date: ISODate("2026-12-16T08:00:00Z"),
    temperature: 34.5
});

printjson(result);
