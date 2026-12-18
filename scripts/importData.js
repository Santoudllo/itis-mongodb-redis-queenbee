
const fs = require("fs");
const path = require("path");
require("dotenv").config();

const mongoose = require("mongoose");
const Inspection = require("../src/models/inspection");
const Measure = require("../src/models/measures");

const DATA_DIR = "C:/Users/lenovo/project/itis-mongodb-redis-queenbee/data";

async function importData() {
    try {
        await mongoose.connect(process.env.MONGODB_URI);
        console.log("MongoDB connecté !");

        const inspections = JSON.parse(
            fs.readFileSync(path.join(DATA_DIR, "inspections.json"), "utf8")
        );

        const measures = JSON.parse(
            fs.readFileSync(path.join(DATA_DIR, "measures.json"), "utf8")
        );

        // Importation des inspections sans doublons
        const inspectionOperations = inspections.map(doc => ({
            updateOne: {
                filter: {
                    ruche_id: doc.ruche_id,
                    date: new Date(doc.date)
                },
                update: { $set: doc },
                upsert: true
            }
        }));

        await Inspection.bulkWrite(inspectionOperations);

        // Importation des mesures sans doublons
        const measureOperations = measures.map(doc => ({
            updateOne: {
                filter: {
                    ruche_id: doc.ruche_id,
                    date: new Date(doc.date)
                },
                update: { $set: doc },
                upsert: true
            }
        }));

        await Measure.bulkWrite(measureOperations);

        console.log("Importation terminée avec succès !");
        console.log("Total inspections :", await Inspection.countDocuments());
        console.log("Total mesures :", await Measure.countDocuments());

    } catch (error) {
        console.error("Erreur d'importation :", error.message);
    } finally {
        await mongoose.disconnect();
    }
}

importData();
