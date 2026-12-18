const mongoose = require("mongoose");

const inspectionSchema = new mongoose.Schema({
    ruche_id: {
        type: String,
        required: true
    },
    date: {
        type: Date,
        required: true
    },
    etat: {
        type: String,
        required: true
    },
    observations: {
        type: [mongoose.Schema.Types.Mixed],
        default: []
    }
}, { timestamps: true });

module.exports = mongoose.model("Inspection", inspectionSchema);