"""Petits outils : JSON, dates, identifiants stables et erreurs de base."""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import psycopg
from pymongo.errors import PyMongoError
from redis.exceptions import RedisError
from app.modeles import Dataset


def canonical_json(document):
    return json.dumps(document, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def fingerprint(document):
    return hashlib.sha256(canonical_json(document).encode("utf-8")).hexdigest()


def document_id(dataset, document):
    return document["email"] if dataset == Dataset.UTILISATEURS else document["code"] if dataset in (Dataset.SITES, Dataset.RUCHES) else document["id"]


def business_key(dataset, document):
    if dataset == Dataset.MESURES:
        return fingerprint([document["provenance"]["source"], document["provenance"]["nature"],
                            document["sujet_type"], document["sujet_id"], document["capteur_id"],
                            document["type"], document["date"]])
    if dataset == Dataset.ALERTES:
        return fingerprint([document["mesure_id"], document["regle"], document["version_regle"]])
    return document_id(dataset, document)


def plain(value):
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items() if not key.startswith("_")}
    if isinstance(value, list):
        return [plain(item) for item in value]
    return value


def bson_document(document):
    result = dict(document)
    for field in ("date", "date_creation", "expire_le"):
        if field in result:
            result[field] = datetime.fromisoformat(result[field].replace("Z", "+00:00"))
    result["provenance"] = dict(result["provenance"])
    result["provenance"]["collecte_le"] = datetime.fromisoformat(result["provenance"]["collecte_le"].replace("Z", "+00:00"))
    return result


class AppError(Exception):
    def __init__(self, status, code, message, details=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.details = details


@contextmanager
def database_errors():
    try:
        yield
    except AppError:
        raise
    except psycopg.IntegrityError:
        raise AppError(409, "conflit_contrainte", "Une référence ou une clé a changé ; aucun écrasement effectué.") from None
    except (psycopg.Error, PyMongoError, RedisError):
        raise AppError(503, "base_indisponible", "Impossible de terminer le contrôle ou l'écriture. Consulter le rapport et relancer sans changer les identifiants.") from None
