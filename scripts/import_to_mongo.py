"""Importer les mesures et inspections via FastAPI, après le référentiel SQL."""
from client import run

if __name__ == "__main__":
    raise SystemExit(run(["mesures", "inspections"]))
