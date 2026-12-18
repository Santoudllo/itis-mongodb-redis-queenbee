const express = require("express");
const router = express.Router();
const Inspection = require("../models/inspection");

router.get("/", async (req, res) => {
    try {
        const inspections = await Inspection.find();
        res.json(inspections);
    } catch (error) {
        res.status(500).json({ message: error.message });
    }
});

module.exports = router;
