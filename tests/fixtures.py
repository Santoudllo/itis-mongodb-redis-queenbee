from datetime import datetime, timedelta, timezone

PROFILES = {
    "temperature_interieure": {"min_c": 0.0, "max_c": 60.0, "alerte_basse_c": 20.0, "alerte_haute_c": 40.0, "version": "test-v1", "justification": "Simulation automatique uniquement"},
    "temperature_exterieure": {"min_c": -20.0, "max_c": 65.0, "alerte_basse_c": 0.0, "alerte_haute_c": 45.0, "version": "test-v1", "justification": "Simulation automatique uniquement"},
}


def datasets():
    now = datetime.now(timezone.utc).replace(microsecond=123456)
    iso = lambda date: date.isoformat().replace("+00:00", "Z")
    provenance = {"source": "tests-synthetiques", "nature": "simulation", "collecte_le": iso(now - timedelta(minutes=30))}
    return {
        "utilisateurs": [{"nom": "Apiculteur Test", "email": "owner@example.org", "provenance": provenance}],
        "sites": [{"code": "Dakar-TEST", "nom": "Rucher de test", "pays": "Sénégal", "latitude": 14.7, "longitude": -17.44, "responsable_email": "owner@example.org", "provenance": provenance}],
        "ruches": [{"code": "RU-TEST", "site_code": "Dakar-TEST", "latitude": 14.7, "longitude": -17.44, "provenance": provenance}],
        "mesures": [{"id": "M-TEST", "sujet_type": "ruche", "sujet_id": "RU-TEST", "capteur_id": "CAP-TEST", "type": "temperature_interieure", "valeur": 45.0, "unite": "C", "date": iso(now - timedelta(hours=1)), "provenance": provenance}],
        "inspections": [{"id": "I-TEST", "ruche_id": "RU-TEST", "date": iso(now - timedelta(hours=2)), "etat": "surveillance", "observations": [{"type": "note", "texte": "Observation synthétique"}], "provenance": provenance}],
        "alertes": [{"id": "A-TEST", "mesure_id": "M-TEST", "regle": "temperature_haute", "version_regle": "test-v1", "gravite": "avertissement", "message": "Alerte synthétique de test", "date_creation": iso(now - timedelta(minutes=5)), "expire_le": iso(now + timedelta(hours=6)), "provenance": provenance}],
    }
