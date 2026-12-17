from datetime import datetime, timedelta
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.modeles import Dataset
from app.outils import bson_document, business_key, plain
from app.outils import AppError


def connect(settings):
    return MongoClient(settings.mongo_uri, serverSelectionTimeoutMS=3000,
                       connectTimeoutMS=3000, socketTimeoutMS=15000, tz_aware=True)


def prepare(settings):
    with connect(settings) as client:
        database = client[settings.mongo_database]
        database.mesures.create_index("_cle_metier", unique=True, partialFilterExpression={"_cle_metier": {"$type": "string"}})
        database.mesures.create_index("_expire_le", expireAfterSeconds=0)
        database.mesures.create_index([("sujet_id", 1), ("date", -1)])
        database.inspections.create_index([("ruche_id", 1), ("date", -1)])


def is_ready(settings):
    try:
        with connect(settings) as client:
            return client[settings.mongo_database].command("ping")["ok"] == 1
    except (PyMongoError, ValueError):
        return False


def existing(settings, dataset, documents):
    if not documents:
        return []
    query = {"_id": {"$in": [doc["id"] for doc in documents]}}
    if dataset == Dataset.MESURES:
        query = {"$or": [query, {"_cle_metier": {"$in": [business_key(dataset, doc) for doc in documents]}}]}
    with connect(settings) as client:
        return [plain(doc) for doc in client[settings.mongo_database][dataset.value].find(query)]


def measures(settings, identifiers):
    if not identifiers:
        return {}
    with connect(settings) as client:
        return {doc["_id"]: doc for doc in client[settings.mongo_database].mesures.find({"_id": {"$in": list(identifiers)}})}


def write(settings, dataset, documents):
    inserted = ignored = 0
    with connect(settings) as client:
        collection = client[settings.mongo_database][dataset.value]
        for doc in documents:
            stored = bson_document(doc)
            stored["_id"] = doc["id"]
            stored["_cle_metier"] = business_key(dataset, doc)
            stored["_validation_version"] = "contrat-v1"
            if dataset == Dataset.MESURES:
                collected = stored["provenance"]["collecte_le"]
                stored["_expire_le"] = collected + timedelta(days=settings.mesures_retention_days)
            try:
                collection.insert_one(stored)
                inserted += 1
            except DuplicateKeyError:
                current = collection.find_one({"_id": doc["id"]})
                if current is None or plain(current) != doc:
                    raise AppError(409, "conflit_identifiant", "Conflit MongoDB ; les éventuelles insertions précédentes restent présentes. Relancer le lot avec les mêmes identifiants.")
                ignored += 1
    return inserted, ignored


def iter_documents(settings, dataset):
    with connect(settings) as client:
        yield from client[settings.mongo_database][dataset.value].find({}).batch_size(500)


def page(settings, dataset, offset, limit):
    with connect(settings) as client:
        return [plain(doc) for doc in client[settings.mongo_database][dataset.value].find().sort("_id", 1).skip(offset).limit(limit)]
