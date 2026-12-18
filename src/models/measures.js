const mongoose = require("mongoose");

const measureSchema = new mongoose.Schema({
    ruche_id: {
        type: String,
        required: true
    },
    date: {
        type: Date,
        required: true
    },
    temperature: Number,
    humidite: Number,
    poids_kg: Number
}, { timestamps: true });

module.exports = mongoose.model("Measure", measureSchema);