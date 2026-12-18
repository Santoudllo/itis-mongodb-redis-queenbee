
require("dotenv").config();

const { MongoClient } = require("mongodb");

async function checkDuplicates() {
    const client = new MongoClient(process.env.MONGODB_URI);

    try {
        await client.connect();
        const db = client.db();

        for (const name of ["inspections", "measures"]) {
            const documents = await db.collection(name).find().toArray();

            const seen = new Set();
            const duplicates = [];

            for (const doc of documents) {
                const key = doc.ruche_id + "_" + new Date(doc.date).toISOString();

                if (seen.has(key)) {
                    duplicates.push(key);
                } else {
                    seen.add(key);
                }
            }

            console.log("\nCollection :", name);
            console.log("Total :", documents.length);
            console.log("Doublons :", duplicates.length);
            console.log(duplicates);
        }
    } catch (error) {
        console.error(error);
    } finally {
        await client.close();
    }
}

checkDuplicates();
