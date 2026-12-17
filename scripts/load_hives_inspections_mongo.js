const fs = require("fs");

const hivesData = JSON.parse(fs.readFileSync("/data/seed/hives_400.json", "utf8"));
const existingCodes = new Set(db.hives.distinct("code"));
const toInsertHives = hivesData.filter(h => !existingCodes.has(h.code));
if (toInsertHives.length > 0) {
  db.hives.insertMany(toInsertHives);
}

const inspData = JSON.parse(fs.readFileSync("/data/seed/inspections_2000.json", "utf8")).map(doc => ({
  ...doc,
  date: new Date(doc.date)
}));
db.inspections.insertMany(inspData);

print("MongoDB hives total       :", db.hives.countDocuments());
print("MongoDB inspections total :", db.inspections.countDocuments());
print("MongoDB measures total    :", db.measures.countDocuments());
