
const mongoose = require("mongoose");

const beeSchema = new mongoose.Schema({
    name: {
        type: String,
        required: true
    },
    species: {
        type: String,
        required: true
    },
    status: {
        type: String,
        enum: ["active", "inactive", "under_observation"],
        default: "active"
    },
    location: {
        type: String,
        required: true
    },
    temperature: {
        type: Number
    },
    humidity: {
        type: Number
    }
}, {
    timestamps: true
});

module.exports = mongoose.model("Bee", beeSchema);

