"""Démonstration en lecture et validation seulement : aucun appel d'import."""
import copy
import json
from pathlib import Path
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API = "http://127.0.0.1:8000"
PROJECT = Path(__file__).resolve().parents[1]


def request(path, documents=None):
    data = None if documents is None else json.dumps(documents).encode("utf-8")
    query = Request(API + path, data=data, headers={"Content-Type": "application/json"})
    try:
        with urlopen(query, timeout=30) as response:
            return response.status, json.loads(response.read())
    except HTTPError as error:
        return error.code, json.loads(error.read())


def main():
    status, health = request("/health/ready")
    assert status == 200 and health.get("status") == "ready", health
    print("Disponibilité : HTTP 200, les trois bases répondent.")

    path = PROJECT / "data/datasets/dataset-mesures.json"
    documents = json.loads(path.read_text(encoding="utf-8-sig"))
    measure = next(document for document in documents if document["type"].startswith("temperature"))

    # Un témoin complet permet d'attribuer le rejet suivant au seul champ modifié.
    status, baseline = request("/validation/mesures", [measure])
    assert status == 200 and baseline.get("valide") is True, baseline
    print("Document témoin complet : HTTP 200, valide=true.")

    attack = copy.deepcopy(measure)
    attack["id"] = {"$ne": None}
    status, rejection = request("/validation/mesures", [attack])
    assert status == 422, rejection
    assert any(item.get("loc") == ["body", 0, "id"] for item in rejection.get("erreurs", [])), rejection
    print("Opérateur $ne dans id : HTTP 422, erreur sur body[0].id.")

    status, rejection = request("/donnees/system.profile")
    assert status == 422, rejection
    assert any(item.get("loc") == ["path", "dataset"] and item.get("type") == "enum"
               for item in rejection.get("erreurs", [])), rejection
    print("Accès à system.profile : HTTP 422, dataset hors Enum.")

    # /validation renvoie un rapport métier. Un HTTP 200 peut contenir valide=false.
    too_hot = copy.deepcopy(measure)
    too_hot["id"] = "DEMO-TEMPERATURE-REFUSEE"
    too_hot["capteur_id"] = "DEMO-CAPTEUR-TEMPERATURE"
    too_hot["valeur"] = 70.0
    status, rejection = request("/validation/mesures", [too_hot])
    assert status == 200 and rejection.get("valide") is False, rejection
    assert any(item.get("code") == "temperature_hors_plage" for item in rejection.get("erreurs", [])), rejection
    assert all(item.get("code") == "temperature_hors_plage" for item in rejection["erreurs"]), rejection
    print("Température de 70 °C : HTTP 200, valide=false, temperature_hors_plage.")

    status, audit = request("/verification/bases")
    assert status == 200 and audit.get("statut") == "ok", audit
    print(f"Audit : {audit['statut']}, {audit['erreurs_total']} erreur(s).")
    for dataset, result in audit["datasets"].items():
        print(f"  {dataset} : {result['nombre']}")
    print("Aucun import ni modification des bases effectués par cette démonstration.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    try:
        main()
    except (AssertionError, URLError, OSError, ValueError, StopIteration) as error:
        print(f"Démonstration interrompue : {error}", file=sys.stderr)
        sys.exit(1)
