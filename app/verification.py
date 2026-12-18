"""Consulter les documents et vérifier les données déjà stockées."""
from datetime import datetime, timedelta, timezone
from pydantic import ValidationError
from app import mongo, postgres, redis
from app.modeles import Dataset, MODELS
from app.outils import business_key, canonical_json, document_id, plain, database_errors
from app.validation import load_profiles, is_expired, schema_errors, semantic_errors


def check_readiness(settings):
    return {"postgres": postgres.is_ready(settings), "mongodb": mongo.is_ready(settings), "redis": redis.is_ready(settings)}


def audit_databases(settings):
    checks = check_readiness(settings)
    if not all(checks.values()):
        return {"statut": "indisponible", "checks": checks, "datasets": {}, "erreurs": []}
    now = datetime.now(timezone.utc)
    details, totals, error_count = [], {}, 0

    def add(dataset, identifier, code, message):
        nonlocal error_count
        error_count += 1
        if len(details) < 100:
            details.append({"dataset": dataset.value, "identifiant": str(identifier), "code": code, "message": message})

    with database_errors():
        refs = postgres.references(settings)
        profiles = load_profiles(settings)
        sql_rows = {dataset: postgres.all_rows(settings, dataset) for dataset in postgres.TABLES}
        users_by_id = {row["id"]: row["email"] for row in sql_rows[Dataset.UTILISATEURS]}
        sites_by_id = {row["id"]: row["code"] for row in sql_rows[Dataset.SITES]}

        def examine(dataset, identifier, value, linked=None):
            before = error_count
            try:
                doc = MODELS[dataset].model_validate(value).model_dump(mode="json")
            except ValidationError as error:
                for issue in schema_errors(error, None):
                    add(dataset, identifier, issue["code"], issue["champ"] + " : " + issue["message"])
                return None, True
            for field, code, message in semantic_errors(settings, dataset, doc, refs, profiles, linked or {}, now):
                add(dataset, identifier, code, field + " : " + message)
            return doc, error_count > before

        for dataset, rows in sql_rows.items():
            invalid = 0
            for row in rows:
                identifier = row.get("id", row.get("code"))
                before = error_count
                doc, _ = examine(dataset, identifier, row["document"])
                if doc:
                    if dataset == Dataset.UTILISATEURS:
                        expected = {"nom": doc["nom"], "email": doc["email"]}
                    elif dataset == Dataset.SITES:
                        expected = {key: doc[key] for key in ("code", "nom", "pays", "latitude", "longitude")}
                        if users_by_id.get(row["utilisateur_id"]) != doc["responsable_email"]:
                            add(dataset, identifier, "relation_incoherente", "Le responsable SQL diffère du document normalisé.")
                    else:
                        expected = {key: doc[key] for key in ("code", "espece", "actif", "tags", "latitude", "longitude")}
                        if sites_by_id.get(row["site_id"]) != doc["site_code"]:
                            add(dataset, identifier, "relation_incoherente", "Le site SQL diffère du document normalisé.")
                    if any(row[key] != value for key, value in expected.items()):
                        add(dataset, identifier, "colonnes_incoherentes", "Les colonnes SQL diffèrent du document normalisé.")
                invalid += error_count > before
            totals[dataset.value] = {"nombre": len(rows), "non_conformes": invalid}

        for dataset in (Dataset.MESURES, Dataset.INSPECTIONS):
            count = invalid = expired = 0
            seen = set()
            for stored in mongo.iter_documents(settings, dataset):
                count += 1
                before = error_count
                identifier = stored.get("_id")
                doc, _ = examine(dataset, identifier, plain(stored))
                if doc:
                    key = business_key(dataset, doc)
                    if key in seen:
                        add(dataset, identifier, "doublon_metier", "Un événement métier apparaît plusieurs fois.")
                    seen.add(key)
                    if stored.get("_id") != doc["id"] or stored.get("_cle_metier") != key:
                        add(dataset, identifier, "identite_incoherente", "L'identité MongoDB ne correspond pas au document.")
                    if stored.get("_validation_version") != "contrat-v1":
                        add(dataset, identifier, "controle_absent", "Le marqueur du contrat validé est absent.")
                    if not isinstance(stored.get("date"), datetime) or not isinstance(stored.get("provenance", {}).get("collecte_le"), datetime):
                        add(dataset, identifier, "date_non_bson", "Les dates doivent être stockées en BSON Date.")
                    if dataset == Dataset.MESURES:
                        expected_expiry = datetime.fromisoformat(doc["provenance"]["collecte_le"].replace("Z", "+00:00")) + timedelta(days=settings.mesures_retention_days)
                        if stored.get("_expire_le") != expected_expiry:
                            add(dataset, identifier, "expiration_incoherente", "L'expiration de la mesure n'est pas conforme à la configuration.")
                        expired += is_expired(settings, dataset, doc, now)
                invalid += error_count > before
            totals[dataset.value] = {"nombre": count, "non_conformes": invalid, "expires_en_attente_de_purge": expired}

        alerts = list(redis.iter_documents(settings))
        linked = mongo.measures(settings, {doc.get("mesure_id") for _, doc, _ in alerts if isinstance(doc, dict)})
        invalid = 0
        with redis.connect(settings) as client:
            for key, raw, ttl in alerts:
                before = error_count
                identifier = raw.get("id", key) if isinstance(raw, dict) else key
                doc, _ = examine(Dataset.ALERTES, identifier, raw, linked)
                if doc:
                    if key != redis.id_key(settings, doc["id"]):
                        add(Dataset.ALERTES, identifier, "identite_incoherente", "La clé Redis ne correspond pas à l'identifiant.")
                    if ttl < 0:
                        add(Dataset.ALERTES, identifier, "ttl_absent", "L'alerte doit avoir une expiration.")
                    expected_ttl = (datetime.fromisoformat(doc["expire_le"].replace("Z", "+00:00")) - datetime.now(timezone.utc)).total_seconds() * 1000
                    if ttl >= 0 and abs(ttl - expected_ttl) > 2000:
                        add(Dataset.ALERTES, identifier, "ttl_incoherent", "Le TTL ne correspond pas à expire_le.")
                    if client.get(redis.event_key(settings, doc)) != canonical_json(doc):
                        add(Dataset.ALERTES, identifier, "index_evenement_incoherent", "L'index de dédoublonnage de l'alerte est absent ou incohérent.")
                    if is_expired(settings, Dataset.ALERTES, doc, now):
                        add(Dataset.ALERTES, identifier, "alerte_expiree", "L'alerte est encore présente après expiration.")
                invalid += error_count > before
        totals["alertes"] = {"nombre": len(alerts), "non_conformes": invalid}
    return {
        "statut": "ok" if error_count == 0 else "anomalies", "checks": checks,
        "datasets": totals, "erreurs_total": error_count, "erreurs": details,
        "erreurs_tronquees": error_count > len(details), "date": now.isoformat(),
    }


def read_dataset(settings, dataset, offset, limit):
    with database_errors():
        if dataset in postgres.TABLES:
            documents = postgres.page(settings, dataset, offset, limit)
        elif dataset in (Dataset.MESURES, Dataset.INSPECTIONS):
            documents = mongo.page(settings, dataset, offset, limit)
        else:
            documents = redis.page(settings, offset, limit)
    return {"dataset": dataset.value, "offset": offset, "limit": limit, "documents": documents}
