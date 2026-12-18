
const Bee = require("../models/Bee");

// Récupérer toutes les abeilles
const getAllBees = async (req, res) => {
    try {
        const bees = await Bee.find();

        res.status(200).json({
            success: true,
            count: bees.length,
            data: bees
        });
    } catch (error) {
        res.status(500).json({
            success: false,
            message: error.message
        });
    }
};

module.exports = {
    getAllBees
};
