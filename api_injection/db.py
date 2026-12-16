"""Connexion MongoDB partagée par les deux API de l'exercice.

Un seul client pour toute l'application (il gère son propre pool de connexions).
Variables d'environnement :
  MONGO_URI      URI MongoDB          (défaut : mongodb://localhost:27017)
  MONGO_DB       nom de la base       (défaut : queenbee)
  USE_MONGOMOCK  "1" pour une base simulée en mémoire (tests sans Docker)
"""
import os
from functools import lru_cache

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGO_DB", "queenbee")


@lru_cache(maxsize=1)
def get_client():
    if os.getenv("USE_MONGOMOCK") == "1":
        import mongomock  # uniquement pour les tests (requirements-dev.txt)
        return mongomock.MongoClient()
    from pymongo import MongoClient
    return MongoClient(MONGO_URI, maxPoolSize=10, serverSelectionTimeoutMS=3000)


def get_db():
    return get_client()[DB_NAME]
