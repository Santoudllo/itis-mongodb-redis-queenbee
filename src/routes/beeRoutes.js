
const express = require("express");
const router = express.Router();

const { getAllBees } = require("../controllers/beeController");

// GET : récupérer toutes les abeilles
router.get("/", getAllBees);

module.exports = router;
