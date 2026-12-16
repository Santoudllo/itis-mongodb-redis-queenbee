"""API de connexion CORRIGÉE : version de référence de l'exercice (jour 2).

Corrections par rapport à app_vulnerable.py :
  1. le corps de la requête doit être un objet JSON ;
  2. toute clé commençant par « $ » (à n'importe quel niveau) est rejetée ;
  3. login et mot de passe doivent être des chaînes non vides, de taille bornée ;
  4. la requête MongoDB porte sur le login seul, le mot de passe est vérifié
     côté application contre un hachage (jamais comparé dans la requête) ;
  5. message d'erreur identique que le login existe ou non.

Lancement :  python app_securisee.py      (écoute sur 127.0.0.1:5002)
"""
from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db

app = Flask(__name__)

TAILLE_MAX = 128
# Haché factice : on le vérifie quand le login n'existe pas, pour que la durée
# de réponse ne révèle pas l'existence d'un compte.
HASH_FACTICE = generate_password_hash("mot-de-passe-factice")


def contient_operateur(valeur):
    """Vrai si une clé commence par « $ » dans la valeur, récursivement."""
    if isinstance(valeur, dict):
        return any(str(cle).startswith("$") or contient_operateur(v) for cle, v in valeur.items())
    if isinstance(valeur, list):
        return any(contient_operateur(v) for v in valeur)
    return False


def chaine_valide(valeur):
    return isinstance(valeur, str) and 0 < len(valeur) <= TAILLE_MAX


def refus(message, code=400):
    return jsonify(ok=False, erreur=message), code


@app.get("/health")
def health():
    return jsonify(status="ok", version="securisee")


@app.post("/login")
def login():
    corps = request.get_json(silent=True)

    # 1. corps JSON de type objet
    if not isinstance(corps, dict):
        return refus("corps JSON attendu")

    # 2. aucune clé d'opérateur MongoDB
    if contient_operateur(corps):
        app.logger.warning("Tentative d'injection rejetée : %s", corps)
        return refus("entrée invalide")

    # 3. types et tailles
    login, mot_de_passe = corps.get("login"), corps.get("mot_de_passe")
    if not (chaine_valide(login) and chaine_valide(mot_de_passe)):
        return refus("entrée invalide")

    # 4. requête sur le login seul, puis vérification du hachage
    utilisateur = get_db().users_secure.find_one({"login": login})
    hash_attendu = utilisateur["hash"] if utilisateur else HASH_FACTICE
    mot_de_passe_ok = check_password_hash(hash_attendu, mot_de_passe)

    # 5. même réponse pour « login inconnu » et « mauvais mot de passe »
    if utilisateur and mot_de_passe_ok:
        return jsonify(ok=True, login=utilisateur["login"], role=utilisateur["role"])
    return refus("identifiants invalides", 401)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5002)
