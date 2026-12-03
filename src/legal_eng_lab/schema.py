"""Export the Obligation model as a JSON Schema file: the output contract for Phase 3.

Usage (from the repo root):
    uv run python -m legal_eng_lab.schema
"""

import json
from pathlib import Path
from typing import Any

from legal_eng_lab.models import Obligation

SCHEMA_PATH = Path("schema/obligation.schema.json")
DIALECT = "https://json-schema.org/draft/2020-12/schema"


def obligation_schema() -> dict[str, Any]:
    return {"$schema": DIALECT} | Obligation.model_json_schema()


def render() -> str:
    """Deterministic text: same model, same bytes, so Git diffs show real changes only."""
    return json.dumps(obligation_schema(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    SCHEMA_PATH.parent.mkdir(exist_ok=True)
    SCHEMA_PATH.write_text(render(), encoding="utf-8")
    print(f"wrote {SCHEMA_PATH}")
