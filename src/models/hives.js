
const mongoose = require("mongoose");

const hiveSchema = new mongoose.Schema({
    code: {
        type: String,
        required: true,
        unique: true
    },
    site: {
        type: String,
        required: true
    },
    espece: {
        type: String,
        required: true
    },
    actif: {
        type: Boolean,
        default: true
    },
    tags: {
        type: [String],
        default: []
    },
    position: {
        type: {
            type: String,
            enum: ["Point"],
            required: true
        },
        coordinates: {
            type: [Number],
            required: true
        }
    }
}, { timestamps: true });

module.exports = mongoose.model("Hive", hiveSchema);
