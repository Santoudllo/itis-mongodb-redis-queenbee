"""Exporter les schémas JSON des fichiers à transmettre aux collègues."""
import argparse
import json
from pathlib import Path
import sys

# Supporte aussi python scripts/export_schemas.py depuis la racine.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pydantic import TypeAdapter
from app.modeles import MODELS

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path("Docs/contrats"))
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for dataset, model in MODELS.items():
        schema = TypeAdapter(list[model]).json_schema()
        schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
        path = args.output_dir / (dataset.value + ".schema.json")
        path.write_text(json.dumps(schema, ensure_ascii=False, indent=2), encoding="utf-8")
        print(path)
