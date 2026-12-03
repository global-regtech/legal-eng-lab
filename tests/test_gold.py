"""The gold set must be valid against the exact source text, and that text must be reproducible."""

from pathlib import Path

import pytest

from legal_eng_lab.corpus import html_to_text, normalize, sha256_hex
from legal_eng_lab.models import Obligation, SourceDoc
from legal_eng_lab.spans import article_bounds

ROOT = Path(__file__).parents[1]
RAW = ROOT / "data/raw/gdpr_2016-679_oj_en.html"
TEXT = ROOT / "data/derived/gdpr_2016-679_oj_en.txt"
MANIFEST = ROOT / "data/derived/gdpr_2016-679_oj_en.manifest.json"
GOLD = ROOT / "gold/art5.jsonl"


@pytest.fixture(scope="module")
def source_text() -> str:
    doc = SourceDoc.model_validate_json(MANIFEST.read_text(encoding="utf-8"))
    raw = RAW.read_bytes()
    text = TEXT.read_text(encoding="utf-8")
    assert sha256_hex(raw) == doc.raw_sha256, "data/raw changed since the manifest was written"
    assert normalize(html_to_text(raw.decode("utf-8"))) == text, "derived text is stale"
    assert sha256_hex(text.encode("utf-8")) == doc.text_sha256
    return text


@pytest.fixture(scope="module")
def gold(source_text: str) -> list[Obligation]:
    lines = GOLD.read_text(encoding="utf-8").splitlines()
    return [
        Obligation.model_validate_json(line, context={"source_text": source_text})
        for line in lines
        if line.strip()
    ]


def test_gold_ids_are_unique(gold: list[Obligation]) -> None:
    ids = [ob.id for ob in gold]
    assert len(ids) == len(set(ids))


def test_gold_spans_sit_inside_article_5(gold: list[Obligation], source_text: str) -> None:
    lo, hi = article_bounds(source_text, 5)
    for ob in gold:
        assert lo <= ob.span.start and ob.span.end <= hi, ob.id


def test_gold_covers_every_paragraph_and_point(gold: list[Obligation]) -> None:
    covered = {(ob.provision.paragraph, ob.provision.point) for ob in gold}
    expected = {(1, p) for p in "abcdef"} | {(2, None)}
    assert expected <= covered, f"missing: {sorted(expected - covered, key=str)}"
