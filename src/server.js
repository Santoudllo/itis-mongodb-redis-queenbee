
const express = require("express");
const cors = require("cors");
require("dotenv").config();
const beeRoutes = require("./routes/beeRoutes");

const connectDB = require("./config/database");
const hiveRoutes = require("./routes/hivesRoute");
const app = express();
const inspectionRoutes = require("./routes/inspectionsroute");
const measureRoutes = require("./routes/measuresroute");
app.use(cors());

app.use(express.json());
app.use("/api/hives", hiveRoutes);
app.use("/api/bees", beeRoutes);
app.use("/api/inspections", inspectionRoutes);
app.use("/api/measures", measureRoutes);

// Route d'accueil
app.get("/", (req, res) => {
    res.status(200).json({
        message: "Bienvenue sur QueenBee API",
        version: "1.0.0",
        status: "Active"
    });
});

const PORT = process.env.PORT || 3000;

const startServer = async () => {
    await connectDB();

    app.listen(PORT, () => {
        console.log(`QueenBee API démarrée sur le port ${PORT}`);
    });
};

startServer();
