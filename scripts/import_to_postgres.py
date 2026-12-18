"""Importer les responsables, puis les sites et les ruches via FastAPI."""
from client import run

if __name__ == "__main__":
    raise SystemExit(run(["utilisateurs", "sites", "ruches"]))
