"""Intégration sur trois bases réelles dans des espaces temporaires dédiés."""
import copy
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import tempfile
import socket
import subprocess
import sys
import threading
import time
import unittest
from unittest.mock import patch
from uuid import uuid4
import uvicorn

import psycopg
from psycopg import sql
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import get_settings
from app.main import create_app
from app import mongo, postgres, redis
from app.modeles import Mesure
from scripts.client import FILES, ImportFailure, import_files, read_files
from fixtures import PROFILES, datasets


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = get_settings()
        cls.name = "qbtest_" + uuid4().hex[:12]
        cls.folder = tempfile.TemporaryDirectory()
        cls.rules_file = Path(cls.folder.name) / "rules.json"
        cls.rules_file.write_text(json.dumps(PROFILES), encoding="utf-8")
        cls.settings = cls.base.model_copy(update={
            "postgres_db": cls.name, "mongo_database": cls.name,
            "redis_prefix": cls.name + ":alerte:", "temperature_rules_path": cls.rules_file,
        })
        with postgres.connect(cls.base, autocommit=True) as connection:
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cls.name)))
        try:
            cls.client_context = TestClient(create_app(cls.settings))
            cls.client = cls.client_context.__enter__()
        except Exception:
            cls.clean()
            raise

    @classmethod
    def clean(cls):
        assert cls.name.startswith("qbtest_")
        with mongo.connect(cls.settings) as client:
            client.drop_database(cls.name)
        with redis.connect(cls.settings) as client:
            keys = list(client.scan_iter(match=cls.settings.redis_prefix + "*"))
            if keys:
                client.delete(*keys)
        with postgres.connect(cls.base, autocommit=True) as connection:
            connection.execute("SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=%s AND pid<>pg_backend_pid()", (cls.name,))
            connection.execute(sql.SQL("DROP DATABASE IF EXISTS {}").format(sql.Identifier(cls.name)))
        cls.folder.cleanup()

    @classmethod
    def tearDownClass(cls):
        cls.client_context.__exit__(None, None, None)
        cls.clean()

    def setUp(self):
        self.rules_file.write_text(json.dumps(PROFILES), encoding="utf-8")
        with postgres.connect(self.settings) as connection:
            connection.execute("TRUNCATE ruches, sites, utilisateurs RESTART IDENTITY CASCADE")
        with mongo.connect(self.settings) as client:
            for name in ("mesures", "inspections"):
                client[self.name][name].delete_many({})
        with redis.connect(self.settings) as client:
            keys = list(client.scan_iter(match=self.settings.redis_prefix + "*"))
            if keys:
                client.delete(*keys)
        self.data = datasets()
        for dataset in ("utilisateurs", "sites", "ruches"):
            response = self.client.post("/imports/" + dataset, json=self.data[dataset])
            self.assertEqual(response.status_code, 200, response.text)

    def post(self, dataset, documents=None, validation=False):
        return self.client.post(("/validation/" if validation else "/imports/") + dataset, json=self.data[dataset] if documents is None else documents)

    def count_measures(self):
        with mongo.connect(self.settings) as client:
            return client[self.name].mesures.count_documents({})

    def test_preview_has_no_side_effect_and_swagger_has_real_models(self):
        response = self.post("mesures", validation=True)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.json()["valide"])
        self.assertEqual(self.count_measures(), 0)
        schema = self.client.get("/openapi.json").json()
        self.assertIn("Mesure", schema["components"]["schemas"])
        self.assertEqual(self.client.get("/health/ready").status_code, 200)

    def test_invalid_temperature_rejects_entire_batch(self):
        invalid = copy.deepcopy(self.data["mesures"][0])
        invalid.update(id="M-BAD", capteur_id="CAP-BAD", valeur=90.0)
        response = self.post("mesures", self.data["mesures"] + [invalid])
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.count_measures(), 0)

    def test_unknown_reference_and_wrong_unit_are_rejected(self):
        invalid = copy.deepcopy(self.data["mesures"][0])
        invalid["sujet_id"] = "RU-INCONNUE"
        self.assertEqual(self.post("mesures", [invalid]).status_code, 422)
        invalid["unite"] = "kg"
        self.assertEqual(self.post("mesures", [invalid]).status_code, 422)
        self.assertEqual(self.count_measures(), 0)

    def test_strict_numbers_and_timezone(self):
        for value in (True, "45", float("nan"), float("inf")):
            invalid = copy.deepcopy(self.data["mesures"][0])
            invalid["valeur"] = value
            with self.assertRaises(ValidationError):
                Mesure.model_validate(invalid)
        invalid = copy.deepcopy(self.data["mesures"][0])
        invalid["date"] = "2026-12-01T10:00:00"
        self.assertEqual(self.post("mesures", [invalid]).status_code, 422)

    def test_idempotence_and_conflicting_identity(self):
        response = self.post("mesures", self.data["mesures"] * 2)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((response.json()["inseres"], response.json()["ignores"]), (1, 1))
        replay = self.post("mesures")
        self.assertEqual(replay.status_code, 200, replay.text)
        self.assertEqual((replay.json()["inseres"], replay.json()["ignores"]), (0, 1))
        contradictory = copy.deepcopy(self.data["mesures"][0])
        contradictory["valeur"] = 44.0
        self.assertEqual(self.post("mesures", [contradictory]).status_code, 409)
        contradictory = copy.deepcopy(self.data["mesures"][0])
        contradictory["id"] = "AUTRE-ID"
        self.assertEqual(self.post("mesures", [contradictory]).status_code, 409)
        self.assertEqual(self.count_measures(), 1)
        replay_sql = self.post("utilisateurs")
        self.assertEqual(replay_sql.json()["ignores"], 1)

    def test_temperature_requires_an_explicit_profile(self):
        self.rules_file.write_text("{}", encoding="utf-8")
        response = self.post("mesures")
        self.assertEqual(response.status_code, 422, response.text)
        self.assertIn("profil_temperature_manquant", response.text)
        self.assertEqual(self.count_measures(), 0)

    def test_unavailable_reference_database_never_bypasses_checks(self):
        with patch("app.validation.postgres.references", side_effect=psycopg.OperationalError()):
            response = self.post("mesures")
        self.assertEqual(response.status_code, 503, response.text)
        self.assertEqual(self.count_measures(), 0)

    def test_alert_is_justified_idempotent_and_expires(self):
        self.assertEqual(self.post("mesures").status_code, 200)
        invalid = copy.deepcopy(self.data["alertes"][0])
        invalid["regle"] = "temperature_basse"
        self.assertEqual(self.post("alertes", [invalid]).status_code, 422)
        response = self.post("alertes")
        self.assertEqual(response.status_code, 200, response.text)
        with redis.connect(self.settings) as client:
            first_ttl = client.pttl(redis.id_key(self.settings, "A-TEST"))
            self.assertGreater(first_ttl, 0)
        replay = self.post("alertes")
        self.assertEqual(replay.json()["ignores"], 1)
        with redis.connect(self.settings) as client:
            self.assertLessEqual(client.pttl(redis.id_key(self.settings, "A-TEST")), first_ttl)
        expired = copy.deepcopy(self.data["alertes"][0])
        older_measure = copy.deepcopy(self.data["mesures"][0])
        older_measure.update(id="M-OLD", capteur_id="CAP-OLD")
        self.assertEqual(self.post("mesures", [older_measure]).status_code, 200)
        expired["mesure_id"] = "M-OLD"
        expired.update(id="A-EXPIREE", date_creation=(datetime.now(timezone.utc)-timedelta(minutes=10)).isoformat(), expire_le=(datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat())
        response = self.post("alertes", [expired])
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual((response.json()["inseres"], response.json()["expires"]), (0, 1))

    def test_audit_detects_corrupted_value_without_changing_it(self):
        self.assertEqual(self.post("mesures").status_code, 200)
        self.assertEqual(self.post("inspections").status_code, 200)
        self.assertEqual(self.post("alertes").status_code, 200)
        report = self.client.get("/verification/bases")
        self.assertEqual(report.status_code, 200, report.text)
        self.assertEqual(report.json()["statut"], "ok", report.text)
        with mongo.connect(self.settings) as client:
            client[self.name].mesures.update_one({"_id": "M-TEST"}, {"$set": {"valeur": 999}})
        report = self.client.get("/verification/bases").json()
        self.assertEqual(report["statut"], "anomalies")
        self.assertGreater(report["datasets"]["mesures"]["non_conformes"], 0)
        self.assertEqual(self.client.get("/donnees/mesures").json()["documents"][0]["valeur"], 999)

    def test_scripts_read_all_files_and_replay_through_api(self):
        with tempfile.TemporaryDirectory() as folder:
            directory = Path(folder)
            with self.assertRaises(ImportFailure):
                read_files(directory, list(FILES))
            for name, filename in FILES.items():
                (directory / filename).write_text(json.dumps(self.data[name]), encoding="utf-8")
            contents = read_files(directory, list(FILES))
            owner = self
            class Adapter:
                def request(self, path, payload=None):
                    response = owner.client.post(path, json=payload) if payload is not None else owner.client.get(path)
                    if response.status_code != 200:
                        raise ImportFailure(response.text)
                    return response.json()
            reports = []
            import_files(Adapter(), contents, 1, reports)
            self.assertEqual(self.count_measures(), 1)
            self.assertEqual(self.client.get("/verification/bases").json()["statut"], "ok")
            reports = []
            import_files(Adapter(), contents, 1, reports)
            self.assertEqual(sum(row["inseres"] for row in reports), 0)

    def test_future_observation_and_sql_conflict(self):
        invalid = copy.deepcopy(self.data["mesures"][0])
        invalid["provenance"]["nature"] = "observation"
        invalid["date"] = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        self.assertEqual(self.post("mesures", [invalid]).status_code, 422)
        user = copy.deepcopy(self.data["utilisateurs"][0])
        user["nom"] = "Autre nom"
        self.assertEqual(self.post("utilisateurs", [user]).status_code, 409)

    def test_command_line_loader_over_http_and_replay(self):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(create_app(self.settings), log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:
                    break
                time.sleep(0.05)
            self.assertTrue(server.started)
            with tempfile.TemporaryDirectory() as folder:
                directory = Path(folder)
                for name, filename in FILES.items():
                    (directory / filename).write_text(json.dumps(self.data[name]), encoding="utf-8")
                command = [sys.executable, "scripts/load_data.py", "--data-dir", str(directory), "--report-dir", str(directory / "reports"), "--api-url", f"http://127.0.0.1:{port}"]
                first = subprocess.run(command, capture_output=True, text=True, timeout=30)
                self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
                second = subprocess.run(command, capture_output=True, text=True, timeout=30)
                self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
                reports = [json.loads(path.read_text()) for path in (directory / "reports").glob("*.json")]
                self.assertEqual(len(reports), 2)
                self.assertTrue(all(report["audit"]["statut"] == "ok" for report in reports))
                self.assertEqual(self.count_measures(), 1)
        finally:
            server.should_exit = True
            thread.join(timeout=10)
            sock.close()


if __name__ == "__main__":
    unittest.main()
