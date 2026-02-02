from __future__ import annotations

import json
from pathlib import Path
from jsonschema import Draft202012Validator

def load_schema(schema_path: str | Path) -> dict:
    p = Path(schema_path)
    return json.loads(p.read_text(encoding="utf-8"))

def validate_or_raise(obj: dict, schema: dict) -> None:
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(obj), key=lambda e: e.path)
    if errors:
        msgs = []
        for e in errors[:10]:
            path = ".".join([str(x) for x in e.path]) or "<root>"
            msgs.append(f"{path}: {e.message}")
        raise ValueError("Schema validation failed:\n" + "\n".join(msgs))
