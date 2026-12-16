"""API de connexion VULNÉRABLE à l'injection NoSQL (exercice, jour 2).

NE JAMAIS déployer ce code : il sert uniquement à reproduire l'attaque.
Lancement :  python app_vulnerable.py      (écoute sur 127.0.0.1:5001)
"""
from flask import Flask, jsonify, request

from db import get_db

app = Flask(__name__)


@app.get("/health")
def health():
    return jsonify(status="ok", version="vulnerable")


@app.post("/login")
def login():
    corps = request.get_json(silent=True)
    if not isinstance(corps, dict):
        corps = {}

    # VULNÉRABLE : les valeurs reçues sont recopiées telles quelles dans le filtre.
    # Si le client envoie {"$ne": null} au lieu d'une chaîne, MongoDB l'interprète
    # comme un opérateur de requête, pas comme une valeur.
    filtre = {
        "login": corps.get("login"),
        "mot_de_passe": corps.get("mot_de_passe"),
    }
    app.logger.warning("Filtre MongoDB exécuté : %s", filtre)

    utilisateur = get_db().users_demo.find_one(filtre)
    if utilisateur:
        return jsonify(ok=True, login=utilisateur["login"], role=utilisateur["role"])
    return jsonify(ok=False, erreur="identifiants invalides"), 401


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5001)
