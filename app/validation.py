"""Contrôler un lot, détecter les doublons, puis autoriser son import."""
from datetime import datetime, timedelta, timezone
import json
from uuid import uuid4
from pydantic import TypeAdapter, ValidationError, model_validator
from app import mongo, postgres, redis
from app.config import Settings
from app.modeles import Dataset, MODELS, Mesure, Number, StrictModel, Text
from app.outils import AppError, database_errors, business_key, document_id, plain


class TemperatureProfile(StrictModel):
    min_c: Number
    max_c: Number
    alerte_basse_c: Number | None = None
    alerte_haute_c: Number | None = None
    version: Text
    justification: Text

    @model_validator(mode="after")
    def ordre(self):
        if self.min_c >= self.max_c:
            raise ValueError("min_c doit être inférieur à max_c")
        for seuil in (self.alerte_basse_c, self.alerte_haute_c):
            if seuil is not None and not self.min_c <= seuil <= self.max_c:
                raise ValueError("Un seuil d'alerte doit appartenir à la plage de plausibilité")
        if self.alerte_basse_c is not None and self.alerte_haute_c is not None and self.alerte_basse_c >= self.alerte_haute_c:
            raise ValueError("Le seuil bas doit précéder le seuil haut")
        return self


def load_profiles(settings: Settings):
    try:
        raw = json.loads(settings.temperature_rules_path.read_text(encoding="utf-8-sig"))
        profiles = TypeAdapter(dict[str, TemperatureProfile]).validate_python(raw)
        if set(profiles) - {"temperature_interieure", "temperature_exterieure"}:
            raise ValueError("Type de température inconnu")
        return profiles
    except (OSError, ValueError, ValidationError):
        raise AppError(503, "configuration_temperature_invalide", "Le fichier des profils de température est absent ou invalide.") from None


def issue(index, field, code, message):
    return {"index": index, "champ": field, "code": code, "message": message}


def schema_errors(error, index):
    return [issue(index, ".".join(map(str, item["loc"])), item["type"], item["msg"])
            for item in error.errors()]


def is_expired(settings, dataset, doc, now):
    if dataset == Dataset.ALERTES:
        return datetime.fromisoformat(doc["expire_le"].replace("Z", "+00:00")) <= now
    if dataset == Dataset.MESURES:
        collected = datetime.fromisoformat(doc["provenance"]["collecte_le"].replace("Z", "+00:00"))
        return collected + timedelta(days=settings.mesures_retention_days) <= now
    return False


def measure_errors(doc, profiles):
    if doc["type"].startswith("temperature"):
        profile = profiles.get(doc["type"])
        if profile is None:
            return [("valeur", "profil_temperature_manquant", "Renseigner un profil justifié dans config/temperature_profiles.json pour ce type de température.")]
        if not profile.min_c <= doc["valeur"] <= profile.max_c:
            return [("valeur", "temperature_hors_plage", "Température hors de la plage de plausibilité configurée.")]
    return []


def semantic_errors(settings, dataset, doc, refs, profiles, linked_measures, now):
    errors = []
    collected = datetime.fromisoformat(doc["provenance"]["collecte_le"].replace("Z", "+00:00"))
    if collected > now + timedelta(minutes=5):
        errors.append(("provenance.collecte_le", "date_future", "La collecte ne peut pas être dans le futur."))
    event = doc.get("date", doc.get("date_creation"))
    if event and doc["provenance"]["nature"] not in ("prevision", "simulation"):
        if datetime.fromisoformat(event.replace("Z", "+00:00")) > now + timedelta(minutes=5):
            errors.append(("date", "date_future", "Une observation ne peut pas être datée dans le futur."))
    if dataset == Dataset.SITES and doc["responsable_email"] not in refs["utilisateurs"]:
        errors.append(("responsable_email", "reference_inconnue", "Le responsable doit être importé avant son site."))
    if dataset == Dataset.RUCHES and doc["site_code"] not in refs["sites"]:
        errors.append(("site_code", "reference_inconnue", "Le site doit être importé avant ses ruches."))
    if dataset == Dataset.INSPECTIONS and doc["ruche_id"] not in refs["ruches"]:
        errors.append(("ruche_id", "reference_inconnue", "La ruche n'existe pas dans PostgreSQL."))
    if dataset == Dataset.MESURES:
        family = "ruches" if doc["sujet_type"] == "ruche" else "sites"
        if doc["sujet_id"] not in refs[family]:
            errors.append(("sujet_id", "reference_inconnue", "Le sujet de la mesure n'existe pas dans PostgreSQL."))
        errors.extend(measure_errors(doc, profiles))
    if dataset == Dataset.ALERTES:
        creation = datetime.fromisoformat(doc["date_creation"].replace("Z", "+00:00"))
        expiration = datetime.fromisoformat(doc["expire_le"].replace("Z", "+00:00"))
        if creation > now + timedelta(minutes=5):
            errors.append(("date_creation", "date_future", "L'alerte ne peut pas être créée dans le futur."))
        if expiration > creation + timedelta(days=settings.alert_max_days):
            errors.append(("expire_le", "conservation_depassee", "L'expiration dépasse la durée maximale configurée."))
        record = linked_measures.get(doc["mesure_id"])
        if not record or record.get("_validation_version") != "contrat-v1":
            errors.append(("mesure_id", "reference_inconnue", "La mesure déclenchante doit avoir été importée et validée par l'API."))
        else:
            try:
                measure = Mesure.model_validate(plain(record)).model_dump(mode="json")
            except ValidationError:
                return errors + [("mesure_id", "mesure_invalide", "La mesure stockée ne respecte plus le contrat.")]
            family = "ruches" if measure["sujet_type"] == "ruche" else "sites"
            if measure["sujet_id"] not in refs[family]:
                errors.append(("mesure_id", "reference_inconnue", "Le sujet de la mesure déclenchante n'existe plus."))
            if is_expired(settings, Dataset.MESURES, measure, now):
                errors.append(("mesure_id", "mesure_expiree", "La mesure déclenchante a dépassé sa durée de conservation."))
            errors.extend(measure_errors(measure, profiles))
            profile = profiles.get(measure["type"])
            if profile is None:
                errors.append(("mesure_id", "type_incompatible", "Cette alerte requiert un profil de température."))
            else:
                if doc["version_regle"] != profile.version:
                    errors.append(("version_regle", "version_inconnue", "La version doit correspondre au profil configuré."))
                high = doc["regle"] == "temperature_haute"
                threshold = profile.alerte_haute_c if high else profile.alerte_basse_c
                triggered = threshold is not None and (measure["valeur"] > threshold if high else measure["valeur"] < threshold)
                if not triggered:
                    errors.append(("regle", "alerte_non_justifiee", "La mesure ne déclenche pas la règle configurée."))
    return errors


def prepare_batch(settings, dataset, documents):
    if len(documents) > settings.max_batch_size:
        raise AppError(413, "lot_trop_grand", f"Maximum {settings.max_batch_size} objets par requête.")
    now = datetime.now(timezone.utc)
    errors, parsed = [], []
    for index, value in enumerate(documents):
        try:
            parsed.append((index, MODELS[dataset].model_validate(value).model_dump(mode="json")))
        except ValidationError as error:
            errors.extend(schema_errors(error, index))
    seen_ids, seen_keys, unique = {}, {}, []
    duplicates = 0
    for index, doc in parsed:
        identifier, identity = document_id(dataset, doc), business_key(dataset, doc)
        previous = seen_ids.get(identifier, seen_keys.get(identity))
        if previous is not None:
            if previous == doc:
                duplicates += 1
            else:
                errors.append(issue(index, "id", "conflit_identifiant", "Un même identifiant ou événement a plusieurs contenus dans le lot."))
        else:
            seen_ids[identifier] = seen_keys[identity] = doc
            unique.append((index, doc))
    with database_errors():
        refs = postgres.references(settings)
        profiles = load_profiles(settings) if dataset in (Dataset.MESURES, Dataset.ALERTES) else {}
        linked = mongo.measures(settings, {doc["mesure_id"] for _, doc in unique}) if dataset == Dataset.ALERTES else {}
        for index, doc in unique:
            for field, code, message in semantic_errors(settings, dataset, doc, refs, profiles, linked, now):
                errors.append(issue(index, field, code, message))
        docs = [doc for _, doc in unique]
        if dataset in postgres.TABLES:
            existing = postgres.existing(settings, dataset, docs)
            current = {key: value for key, value in existing.items()}
            existing_keys = {}
        else:
            records = mongo.existing(settings, dataset, docs) if dataset in (Dataset.MESURES, Dataset.INSPECTIONS) else redis.existing(settings, docs)
            current, existing_keys = {}, {}
            for record in records:
                try:
                    current[document_id(dataset, record)] = record
                    existing_keys[business_key(dataset, record)] = record
                except (KeyError, TypeError):
                    errors.append(issue(None, "id", "donnee_stockee_invalide", "Une donnée correspondante en base ne respecte pas le contrat."))
        already = 0
        for index, doc in unique:
            identifier, identity = document_id(dataset, doc), business_key(dataset, doc)
            present = identifier in current or identity in existing_keys
            value = current.get(identifier, existing_keys.get(identity))
            if present:
                if value == doc:
                    already += 1
                else:
                    errors.append(issue(index, "id", "conflit_identifiant", "L'identifiant ou l'événement existe en base avec un autre contenu."))
    expired = [doc for _, doc in unique if is_expired(settings, dataset, doc, now)]
    report = {
        "dataset": dataset.value, "version_contrat": "1", "valide": not errors,
        "recus": len(documents), "uniques": len(unique), "doublons_lot": duplicates,
        "deja_presents": already, "expires": len(expired), "erreurs": errors,
    }
    active = [doc for _, doc in unique if not is_expired(settings, dataset, doc, now)]
    return report, active


def validate_dataset(dataset, documents, settings):
    report, _ = prepare_batch(settings, dataset, documents)
    return report


def import_dataset(dataset, documents, settings):
    report, active = prepare_batch(settings, dataset, documents)
    if not report["valide"]:
        conflict = any(error["code"] == "conflit_identifiant" for error in report["erreurs"])
        raise AppError(409 if conflict else 422, "lot_refuse", "Aucune écriture effectuée : le lot contient des erreurs.", report)
    if dataset in postgres.TABLES:
        repository = postgres
    elif dataset in (Dataset.MESURES, Dataset.INSPECTIONS):
        repository = mongo
    else:
        repository = redis
    with database_errors():
        inserted, ignored = repository.write(settings, dataset, active)
    return {
        **report, "import_id": str(uuid4()), "inseres": inserted,
        "ignores": ignored + report["doublons_lot"], "statut": "ok",
    }
