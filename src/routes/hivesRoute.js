
const express = require("express");
const router = express.Router();

const Hive = require("../models/hives");

// GET : récupérer toutes les ruches
router.get("/", async (req, res) => {
    try {
        const hives = await Hive.find();
        res.status(200).json(hives);
    } catch (error) {
        res.status(500).json({
            message: "Erreur lors de la récupération des ruches",
            error: error.message
        });
    }
});

// GET : récupérer une ruche par son code
router.get("/:code", async (req, res) => {
    try {
        const hive = await Hive.findOne({
            code: req.params.code
        });

        if (!hive) {
            return res.status(404).json({
                message: "Ruche introuvable"
            });
        }

        res.status(200).json(hive);

    } catch (error) {
        res.status(500).json({
            message: "Erreur lors de la récupération de la ruche",
            error: error.message
        });
    }
});

module.exports = router;
