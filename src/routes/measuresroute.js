
const express = require("express");
const router = express.Router();
const Measure = require("../models/measures");

router.get("/", async (req, res) => {
    try {
        const measures = await Measure.find();
        res.json(measures);
    } catch (error) {
        res.status(500).json({ message: error.message });
    }
});

module.exports = router;
