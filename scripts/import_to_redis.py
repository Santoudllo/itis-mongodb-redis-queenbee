"""Importer les alertes via FastAPI, après leurs mesures déclenchantes."""
from client import run

if __name__ == "__main__":
    raise SystemExit(run(["alertes"]))
