"""The exported JSON Schema is current, valid, and checks shape but not truth."""

# jsonschema's type stubs leave one overload partly untyped; strict Pyright flags every call.
# pyright: reportUnknownMemberType=false

import json
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError

from legal_eng_lab.models import Obligation
from legal_eng_lab.schema import obligation_schema, render

COMMITTED = Path(__file__).parents[1] / "schema/obligation.schema.json"
VALIDATOR = Draft202012Validator(obligation_schema())


def test_committed_schema_is_up_to_date() -> None:
    assert COMMITTED.read_text(encoding="utf-8") == render(), (
        "models changed: run `uv run python -m legal_eng_lab.schema` and commit the result"
    )


def test_schema_is_valid_draft_2020_12() -> None:
    Draft202012Validator.check_schema(obligation_schema())


def test_every_object_is_closed() -> None:
    schema = obligation_schema()
    objects = [schema, *schema["$defs"].values()]
    assert all(obj["additionalProperties"] is False for obj in objects)


def test_every_gold_record_fits_the_schema(gold_lines: list[str]) -> None:
    for line in gold_lines:
        VALIDATOR.validate(json.loads(line))


def first_gold(gold_lines: list[str]) -> dict[str, Any]:
    return json.loads(gold_lines[0])


@pytest.mark.parametrize(
    ("path", "value"),
    [
        pytest.param(("modality",), "duty", id="invented-modality"),
        pytest.param(("confidence",), 0.9, id="invented-field"),
        pytest.param(("span", "start"), "12", id="offset-as-text"),
    ],
)
def test_schema_catches_shape_errors(
    gold_lines: list[str], path: tuple[str, ...], value: object
) -> None:
    record = first_gold(gold_lines)
    target = record
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert not VALIDATOR.is_valid(record)


@pytest.mark.parametrize(
    ("path", "value"),
    [
        pytest.param(("span", "quote"), "processed legally", id="paraphrased-quote"),
        pytest.param(("id",), "art5-1-f-01", id="id-does-not-match-provision"),
        pytest.param(("span", "start"), 999_999, id="start-after-end"),
    ],
)
def test_schema_misses_truth_errors_that_pydantic_catches(
    gold_lines: list[str], source_text: str, path: tuple[str, ...], value: object
) -> None:
    record = first_gold(gold_lines)
    target = record
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    assert VALIDATOR.is_valid(record)  # the schema is satisfied...
    with pytest.raises(ValidationError):  # ...but the record is still false
        Obligation.model_validate_json(json.dumps(record), context={"source_text": source_text})
