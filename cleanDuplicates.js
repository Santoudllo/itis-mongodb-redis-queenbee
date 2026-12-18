
require("dotenv").config();

const { MongoClient } = require("mongodb");

async function cleanDuplicates() {
    const client = new MongoClient(process.env.MONGODB_URI);

    try {
        await client.connect();
        const db = client.db();

        for (const name of ["inspections", "measures"]) {
            const collection = db.collection(name);

            // Trier les documents pour conserver le plus ancien.
            const groups = await collection.aggregate([
                { $sort: { _id: 1 } },
                {
                    $group: {
                        _id: {
                            ruche_id: "$ruche_id",
                            date: "$date"
                        },
                        ids: { $push: "$_id" }
                    }
                },
                { $match: { "ids.1": { $exists: true } } }
            ]).toArray();

            // Garder le premier document et sélectionner les copies.
            const idsToDelete = groups.flatMap(group => group.ids.slice(1));

            if (idsToDelete.length > 0) {
                await collection.deleteMany({
                    _id: { $in: idsToDelete }
                });
            }

            console.log(name + " : " + idsToDelete.length + " doublons supprimés.");
            console.log(name + " : " + await collection.countDocuments() + " documents restants.");
        }

    } catch (error) {
        console.error("Erreur :", error.message);
    } finally {
        await client.close();
    }
}

cleanDuplicates();
