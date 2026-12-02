"""Kata P1.04: exact-match provenance. Every case here is a way an extractor can lie."""

import unicodedata
from typing import Any

import pytest
from pydantic import ValidationError

from legal_eng_lab.models import SourceSpan

LQ = unicodedata.lookup("LEFT SINGLE QUOTATION MARK")
RQ = unicodedata.lookup("RIGHT SINGLE QUOTATION MARK")
SOURCE = (
    "(a) processed lawfully, fairly and in a transparent manner in relation to the data subject "
    f"({LQ}lawfulness, fairness and transparency{RQ});"
)
CTX = {"source_text": SOURCE}
QUOTE = "processed lawfully, fairly"
START = SOURCE.index(QUOTE)
END = START + len(QUOTE)


def span(**overrides: Any) -> dict[str, Any]:
    return {"start": START, "end": END, "quote": QUOTE} | overrides


def test_exact_quote_is_accepted() -> None:
    assert SourceSpan.model_validate(span(), context=CTX).quote == QUOTE


@pytest.mark.parametrize(
    ("data", "message"),
    [
        pytest.param(span(start=START + 1, end=END + 1), "does not match", id="shifted-by-one"),
        pytest.param(
            span(quote="processed legally, fairly"), "characters but the span", id="paraphrase"
        ),
        pytest.param(
            span(quote="processed Lawfully, fairly"), "does not match", id="same-length-edit"
        ),
        pytest.param(span(start=END, end=START), "must be before", id="start-after-end"),
        pytest.param(
            span(start=len(SOURCE), end=len(SOURCE) + len(QUOTE)), "runs past", id="past-the-end"
        ),
        pytest.param(span(confidence=0.9), "Extra inputs", id="invented-field"),
    ],
)
def test_corrupted_span_is_rejected(data: dict[str, Any], message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        SourceSpan.model_validate(data, context=CTX)


def test_straight_quotes_do_not_match_curly_quotes() -> None:
    quote = "('lawfulness, fairness and transparency')"
    start = SOURCE.index("(" + LQ)
    with pytest.raises(ValidationError, match="does not match"):
        SourceSpan.model_validate(
            {"start": start, "end": start + len(quote), "quote": quote}, context=CTX
        )


def test_missing_source_is_rejected() -> None:
    with pytest.raises(ValidationError, match="no source_text"):
        SourceSpan.model_validate(span())


def test_direct_construction_is_refused() -> None:
    # Pydantic cannot pass context to SourceSpan(...), so an unchecked span cannot exist.
    with pytest.raises(ValidationError, match="no source_text"):
        SourceSpan(start=START, end=END, quote=QUOTE)


def test_context_reaches_nested_spans_from_json() -> None:
    from legal_eng_lab.models import Obligation

    line = (
        '{"id": "art5-1-a-01", "provision": {"article": 5, "paragraph": 1, "point": "a"},'
        ' "actor": "controller", "modality": "obligation", "action": "process lawfully",'
        ' "span": {"start": 0, "end": 3, "quote": "xyz"}}'
    )
    with pytest.raises(ValidationError, match="does not match"):
        Obligation.model_validate_json(line, context=CTX)
