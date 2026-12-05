"""P1.9: property-based tests. Hypothesis generates the inputs; we state what must always hold."""

import json

from hypothesis import given, settings
from hypothesis import strategies as st
from pydantic import ValidationError

from legal_eng_lab.corpus import html_to_text, normalize
from legal_eng_lab.models import Obligation, SourceSpan

GATE = settings(max_examples=1000)  # the Phase 1 exit gate asks for 1,000 examples


@GATE
@given(st.text())
def test_normalize_is_idempotent(text: str) -> None:
    once = normalize(text)
    assert normalize(once) == once


@GATE
@given(st.text())
def test_normalized_text_has_no_blank_lines_or_edge_spaces(text: str) -> None:
    result = normalize(text)
    if result == "":
        return  # empty or whitespace-only input normalizes to nothing at all
    lines = result.split("\n")
    assert lines[-1] == ""  # non-empty output always ends with exactly one newline
    for line in lines[:-1]:
        assert line == line.strip() != ""


@GATE
@given(st.text())
def test_html_to_text_never_crashes(html: str) -> None:
    assert isinstance(html_to_text(html), str)


@st.composite
def source_and_span(draw: st.DrawFn) -> tuple[str, int, int]:
    source = draw(st.text(min_size=1))
    start = draw(st.integers(min_value=0, max_value=len(source) - 1))
    end = draw(st.integers(min_value=start + 1, max_value=len(source)))
    return source, start, end


@GATE
@given(source_and_span())
def test_any_true_quote_is_accepted(case: tuple[str, int, int]) -> None:
    source, start, end = case
    span = {"start": start, "end": end, "quote": source[start:end]}
    SourceSpan.model_validate(span, context={"source_text": source})


@GATE
@given(source_and_span(), st.data())
def test_any_altered_quote_is_rejected(case: tuple[str, int, int], data: st.DataObject) -> None:
    source, start, end = case
    true_quote = source[start:end]
    fake = data.draw(st.text(min_size=len(true_quote), max_size=len(true_quote)))
    span = {"start": start, "end": end, "quote": fake}
    if fake == true_quote:
        return  # Hypothesis happened to draw the real quote; nothing to test
    try:
        SourceSpan.model_validate(span, context={"source_text": source})
    except ValidationError:
        return
    raise AssertionError(f"accepted a quote that is not in the source: {fake!r}")


JSONISH = st.recursive(
    st.none() | st.booleans() | st.integers() | st.floats(allow_nan=False) | st.text(),
    lambda children: st.lists(children) | st.dictionaries(st.text(), children),
    max_leaves=20,
)


@GATE
@given(st.dictionaries(st.sampled_from(["start", "end", "quote", "extra"]), JSONISH))
def test_span_validation_never_crashes(data: dict[str, object]) -> None:
    try:
        SourceSpan.model_validate(data, context={"source_text": "processed lawfully"})
    except ValidationError:
        pass  # rejecting is fine; any OTHER exception is a crash and fails the test


@GATE
@given(st.text())
def test_obligation_json_never_crashes(raw: str) -> None:
    try:
        Obligation.model_validate_json(raw, context={"source_text": "processed lawfully"})
    except ValidationError:
        pass


@GATE
@given(JSONISH)
def test_obligation_from_any_json_value_never_crashes(value: object) -> None:
    try:
        Obligation.model_validate_json(json.dumps(value), context={"source_text": "x"})
    except ValidationError:
        pass
