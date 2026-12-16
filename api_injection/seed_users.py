"""Crée les comptes de démonstration de l'exercice (idempotent : relançable).

  users_demo    mots de passe EN CLAIR : réservés à l'API vulnérable.
                Anti-pattern volontaire, uniquement pour cet exercice.
  users_secure  mots de passe hachés : utilisés par l'API corrigée.

Usage :  python seed_users.py
"""
from werkzeug.security import generate_password_hash

from db import get_db

UTILISATEURS = [
    {"login": "admin", "mot_de_passe": "Admin#Queen2026", "role": "administrateur"},
    {"login": "coordinateur1", "mot_de_passe": "Coord!Kolda03", "role": "coordinateur"},
    {"login": "apiculteur1", "mot_de_passe": "Miel2026*Abeille", "role": "apiculteur"},
]


def seed(db=None):
    db = db if db is not None else get_db()

    db.users_demo.delete_many({})
    db.users_demo.insert_many([dict(u) for u in UTILISATEURS])

    db.users_secure.delete_many({})
    db.users_secure.insert_many([
        {"login": u["login"], "hash": generate_password_hash(u["mot_de_passe"]), "role": u["role"]}
        for u in UTILISATEURS
    ])
    db.users_secure.create_index("login", unique=True)
    return len(UTILISATEURS)


if __name__ == "__main__":
    n = seed()
    print(f"{n} comptes créés dans users_demo (clair) et users_secure (hachés).")
    print("Comptes : " + ", ".join(u["login"] for u in UTILISATEURS))
