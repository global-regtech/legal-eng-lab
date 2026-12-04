"""P1.8: a catalogue of corrupted records. Each must be rejected, for exactly one, named reason.

Every case starts from a real gold record and breaks one thing, so a rejection can only have
one cause. The expected location and error type make the message "precise" in a checkable way.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pytest
from pydantic import ValidationError

from legal_eng_lab.models import Obligation

Record = dict[str, Any]
DELETE = object()  # marker: remove the field instead of replacing it


@dataclass(frozen=True)
class Corruption:
    name: str
    path: tuple[str, ...]  # where to plant the error, e.g. ("span", "quote")
    value: Callable[[Record], object]  # the bad value, computed from the good record
    loc: tuple[str, ...]  # where Pydantic must say the error is
    error_type: str  # Pydantic's machine-readable error type
    says: str  # words the human-readable message must contain


def _shift(r: Record) -> dict[str, Any]:
    s = r["span"]
    return {"start": s["start"] + 1, "end": s["end"] + 1, "quote": s["quote"]}


def _past_end(r: Record) -> dict[str, Any]:
    q = r["span"]["quote"]
    return {"start": 10_000_000, "end": 10_000_000 + len(q), "quote": q}


CATALOGUE = [
    Corruption("shifted-offsets", ("span",), _shift, ("span",), "value_error", "does not match"),
    Corruption(
        "paraphrased-quote",
        ("span", "quote"),
        lambda r: r["span"]["quote"].replace("lawfully", "legally"),
        ("span",),
        "value_error",
        "characters but the span",
    ),
    Corruption(
        "one-letter-changed",
        ("span", "quote"),
        lambda r: r["span"]["quote"].replace("processed", "Processed", 1),
        ("span",),
        "value_error",
        "does not match",
    ),
    Corruption("quote-past-end", ("span",), _past_end, ("span",), "value_error", "runs past"),
    Corruption(
        "unknown-actor",
        ("actor",),
        lambda r: "the business",
        ("actor",),
        "literal_error",
        "Input should be",
    ),
    Corruption(
        "invented-modality",
        ("modality",),
        lambda r: "duty",
        ("modality",),
        "literal_error",
        "Input should be",
    ),
    Corruption(
        "invented-field",
        ("confidence",),
        lambda r: 0.9,
        ("confidence",),
        "extra_forbidden",
        "Extra inputs are not permitted",
    ),
    Corruption("missing-span", ("span",), lambda r: DELETE, ("span",), "missing", "Field required"),
    Corruption(
        "offset-as-text",
        ("span", "start"),
        lambda r: str(r["span"]["start"]),
        ("span", "start"),
        "int_type",
        "valid integer",
    ),
    Corruption(
        "id-wrong-provision",
        ("id",),
        lambda r: "art5-1-f-01",
        (),
        "value_error",
        "does not match provision",
    ),
    Corruption(
        "point-without-paragraph",
        ("provision",),
        lambda r: {"article": 5, "point": "a"},
        ("provision",),
        "value_error",
        "a point needs a paragraph",
    ),
    Corruption(
        "empty-action", ("action",), lambda r: "", ("action",), "string_too_short", "at least 3"
    ),
    Corruption(
        "article-not-covered",
        ("provision", "article"),
        lambda r: 100,
        ("provision", "article"),
        "less_than_equal",
        "less than or equal to 99",
    ),
]


def corrupt(record: Record, c: Corruption) -> Record:
    bad = json.loads(json.dumps(record))  # a deep copy, so the good record is never touched
    target = bad
    for key in c.path[:-1]:
        target = target[key]
    value = c.value(record)
    if value is DELETE:
        del target[c.path[-1]]
    else:
        target[c.path[-1]] = value
    return bad


@pytest.fixture(scope="module")
def base(gold_lines: list[str]) -> Record:
    """The Art. 5(1)(a) gold record: several corruptions edit the words "processed lawfully"."""
    for line in gold_lines:
        record: Record = json.loads(line)
        if "processed lawfully" in record["span"]["quote"]:
            return record
    pytest.fail("no gold record quotes 'processed lawfully' (Art. 5(1)(a))")


def test_the_base_record_is_valid(base: Record, source_text: str) -> None:
    Obligation.model_validate_json(json.dumps(base), context={"source_text": source_text})


def test_catalogue_has_at_least_ten_distinct_cases() -> None:
    names = [c.name for c in CATALOGUE]
    assert len(names) >= 10
    assert len(names) == len(set(names))


@pytest.mark.parametrize("c", CATALOGUE, ids=lambda c: c.name)
def test_corrupted_record_is_rejected_precisely(
    base: Record, source_text: str, c: Corruption
) -> None:
    bad = corrupt(base, c)
    with pytest.raises(ValidationError) as exc_info:
        Obligation.model_validate_json(json.dumps(bad), context={"source_text": source_text})
    errors = exc_info.value.errors()
    assert len(errors) == 1, f"expected one error, got {len(errors)}: {errors}"
    assert errors[0]["loc"] == c.loc
    assert errors[0]["type"] == c.error_type
    assert c.says in errors[0]["msg"]
