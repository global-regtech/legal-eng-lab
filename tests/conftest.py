"""Fixtures shared by every test file. pytest loads this file automatically."""

from pathlib import Path

import pytest

from legal_eng_lab.corpus import html_to_text, normalize, sha256_hex
from legal_eng_lab.models import Obligation, SourceDoc

ROOT = Path(__file__).parents[1]
RAW = ROOT / "data/raw/gdpr_2016-679_oj_en.html"
TEXT = ROOT / "data/derived/gdpr_2016-679_oj_en.txt"
MANIFEST = ROOT / "data/derived/gdpr_2016-679_oj_en.manifest.json"
GOLD = ROOT / "gold/art5.jsonl"


@pytest.fixture(scope="session")
def source_text() -> str:
    doc = SourceDoc.model_validate_json(MANIFEST.read_text(encoding="utf-8"))
    raw = RAW.read_bytes()
    text = TEXT.read_text(encoding="utf-8")
    assert sha256_hex(raw) == doc.raw_sha256, "data/raw changed since the manifest was written"
    assert normalize(html_to_text(raw.decode("utf-8"))) == text, "derived text is stale"
    assert sha256_hex(text.encode("utf-8")) == doc.text_sha256
    return text


@pytest.fixture(scope="session")
def gold_lines() -> list[str]:
    return [line for line in GOLD.read_text(encoding="utf-8").splitlines() if line.strip()]


@pytest.fixture(scope="session")
def gold(source_text: str, gold_lines: list[str]) -> list[Obligation]:
    return [
        Obligation.model_validate_json(line, context={"source_text": source_text})
        for line in gold_lines
    ]
