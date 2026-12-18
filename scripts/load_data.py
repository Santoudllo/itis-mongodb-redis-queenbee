"""Orchestration complète : PostgreSQL, MongoDB, Redis puis audit final."""
from client import run

if __name__ == "__main__":
    raise SystemExit(run(["utilisateurs", "sites", "ruches", "mesures", "inspections", "alertes"], audit=True))
