"""Client HTTP commun aux scripts ; aucun accès direct aux bases."""
import argparse
import json
import os
from pathlib import Path
import time
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

FILES = {
    "utilisateurs": "dataset-utilisateurs.json", "sites": "dataset-sites.json",
    "ruches": "dataset-ruches.json", "mesures": "dataset-mesures.json",
    "inspections": "dataset-inspections.json", "alertes": "dataset-alertes.json",
}


class ImportFailure(Exception):
    pass


class Client:
    def __init__(self, base_url):
        self.base_url = base_url.rstrip("/")

    def request(self, path, payload=None):
        data = None if payload is None else json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        request = Request(self.base_url + path, data=data, headers={"Content-Type": "application/json"})
        for attempt in range(3):
            try:
                with urlopen(request, timeout=30) as response:
                    return json.load(response)
            except HTTPError as error:
                try:
                    detail = json.load(error)
                except (ValueError, OSError):
                    detail = {"message": "Réponse HTTP non JSON"}
                if error.code == 503 and attempt < 2:
                    time.sleep(attempt + 1)
                    continue
                raise ImportFailure(json.dumps({"http": error.code, "route": path, "detail": detail}, ensure_ascii=False)) from None
            except (URLError, TimeoutError, OSError):
                if attempt < 2:
                    time.sleep(attempt + 1)
                    continue
                raise ImportFailure("API inaccessible ; relancer avec les mêmes identifiants pour reprendre sans doublons.") from None

    def wait_ready(self):
        for _ in range(30):
            try:
                return self.request("/health/ready")
            except ImportFailure:
                time.sleep(1)
        raise ImportFailure("L'API n'est pas prête après les tentatives de connexion.")


def read_files(directory, datasets):
    missing = [FILES[name] for name in datasets if not (directory / FILES[name]).is_file()]
    if missing:
        raise ImportFailure("En attente des données des collègues. Fichiers manquants : " + ", ".join(missing))
    result = {}
    for dataset in datasets:
        path = directory / FILES[dataset]
        try:
            # Refuser aussi les constantes non JSON NaN/Infinity.
            values = json.loads(path.read_text(encoding="utf-8-sig"), parse_constant=lambda value: (_ for _ in ()).throw(ValueError("Nombre non JSON")))
        except (OSError, ValueError):
            raise ImportFailure(f"Fichier illisible ou JSON invalide : {path.name}") from None
        if not isinstance(values, list) or any(not isinstance(value, dict) for value in values):
            raise ImportFailure(f"{path.name} doit contenir un tableau JSON d'objets.")
        result[dataset] = values
    return result


def import_files(client, contents, batch_size, reports):
    for dataset, documents in contents.items():
        total = {"dataset": dataset, "recus": len(documents), "inseres": 0, "ignores": 0, "expires": 0, "lots": 0}
        reports.append(total)
        for offset in range(0, len(documents), batch_size):
            result = client.request("/imports/" + dataset, documents[offset:offset + batch_size])
            for counter in ("inseres", "ignores", "expires"):
                total[counter] += result[counter]
            total["lots"] += 1
        print(json.dumps(total, ensure_ascii=False), flush=True)


def run(datasets, audit=False):
    parser = argparse.ArgumentParser(description="Charger les JSON des collègues via les imports contrôlés FastAPI.")
    parser.add_argument("--data-dir", type=Path, default=Path(os.environ.get("DATA_DIR", "data/datasets")))
    parser.add_argument("--api-url", default=os.environ.get("API_BASE_URL", "http://localhost:8000"))
    parser.add_argument("--report-dir", type=Path, default=Path(os.environ.get("REPORT_DIR", "data/rejets")))
    parser.add_argument("--batch-size", type=int, default=500)
    args = parser.parse_args()
    report = {"run_id": str(uuid4()), "date": datetime.now(timezone.utc).isoformat(), "statut": "en_cours", "datasets": []}
    code = 0
    try:
        if args.batch_size < 1:
            raise ImportFailure("La taille des lots doit être positive.")
        contents = read_files(args.data_dir, datasets)
        client = Client(args.api_url)
        client.wait_ready()
        rules = client.request("/configuration/regles")
        import_files(client, contents, min(args.batch_size, rules["max_batch_size"]), report["datasets"])
        if audit:
            report["audit"] = client.request("/verification/bases")
            if report["audit"]["statut"] != "ok":
                raise ImportFailure("L'audit final signale des anomalies ; consulter le rapport.")
        report["statut"] = "ok"
    except (ImportFailure, ValueError) as error:
        code = 1
        report["statut"] = "echec"
        report["message"] = str(error)
        report["reprise"] = "Les lots précédemment réussis sont conservés. Corriger le problème puis relancer avec les mêmes identifiants."
    finally:
        args.report_dir.mkdir(parents=True, exist_ok=True)
        path = args.report_dir / ("chargement-" + report["run_id"] + ".json")
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps({"statut": report["statut"], "rapport": str(path), "message": report.get("message")}, ensure_ascii=False), flush=True)
    return code
