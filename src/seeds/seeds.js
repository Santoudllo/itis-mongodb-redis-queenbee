
require("dotenv").config();

const mongoose = require("mongoose");
const connectDB = require("../config/database");
const Bee = require("../models/Bee");

const bees = [
    {
        name: "Abeille-001",
        species: "Apis mellifera",
        status: "active",
        location: "Zone A",
        temperature: 25.4,
        humidity: 62
    },
    {
        name: "Abeille-002",
        species: "Apis mellifera",
        status: "active",
        location: "Zone B",
        temperature: 24.8,
        humidity: 60
    },
    {
        name: "Abeille-003",
        species: "Bombus terrestris",
        status: "under_observation",
        location: "Zone A",
        temperature: 26.1,
        humidity: 65
    },
    {
        name: "Abeille-004",
        species: "Apis mellifera",
        status: "inactive",
        location: "Zone C",
        temperature: 23.9,
        humidity: 58
    },
    {
        name: "Abeille-005",
        species: "Bombus terrestris",
        status: "active",
        location: "Zone B",
        temperature: 25.7,
        humidity: 63
    },
    {
        name: "Abeille-006",
        species: "Apis mellifera",
        status: "active",
        location: "Zone C",
        temperature: 24.5,
        humidity: 61
    },
    {
        name: "Abeille-007",
        species: "Apis mellifera",
        status: "under_observation",
        location: "Zone A",
        temperature: 26.3,
        humidity: 67
    },
    {
        name: "Abeille-008",
        species: "Bombus terrestris",
        status: "inactive",
        location: "Zone B",
        temperature: 23.7,
        humidity: 57
    },
    {
        name: "Abeille-009",
        species: "Apis mellifera",
        status: "active",
        location: "Zone C",
        temperature: 25.1,
        humidity: 64
    },
    {
        name: "Abeille-010",
        species: "Apis mellifera",
        status: "active",
        location: "Zone A",
        temperature: 24.9,
        humidity: 60
    }
];

const seedDatabase = async () => {
    try {
        await connectDB();

        // Évite de créer des doublons si le script est relancé.
        await Bee.deleteMany({
            name: { $in: bees.map(bee => bee.name) }
        });

        const insertedBees = await Bee.insertMany(bees);

        console.log(`${insertedBees.length} abeilles fictives ajoutées !`);
    } catch (error) {
        console.error("Erreur lors de l'insertion :", error.message);
    } finally {
        await mongoose.disconnect();
    }
};

seedDatabase();

