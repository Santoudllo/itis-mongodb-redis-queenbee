
const { Pool } = require("pg");

const pool = new Pool({
    host: process.env.POSTGRES_HOST,
    port: Number(process.env.POSTGRES_PORT),
    user: process.env.POSTGRES_USER,
    password: process.env.POSTGRES_PASSWORD,
    database: process.env.POSTGRES_DB
});

pool.on("connect", () => {
    console.log("Connexion PostgreSQL établie !");
});

pool.on("error", (error) => {
    console.error("Erreur PostgreSQL :", error.message);
});

pool.query("SELECT NOW()")
    .then(result => console.log("Test PostgreSQL réussi :", result.rows[0]))
    .catch(error => console.error("Échec du test PostgreSQL :", error.message));

module.exports = pool;
