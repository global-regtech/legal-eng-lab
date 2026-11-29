import json
import unicodedata
from pathlib import Path

import pytest

from legal_eng_lab.corpus import NORMALIZATION, html_to_text, normalize, prepare, sha256_hex

# Invisible or look-alike characters, named so the test reads clearly (and survives copy-paste).
NBSP = unicodedata.lookup("NO-BREAK SPACE")
COMBINING_ACUTE = unicodedata.lookup("COMBINING ACUTE ACCENT")
E_ACUTE = unicodedata.lookup("LATIN SMALL LETTER E WITH ACUTE")
LQ = unicodedata.lookup("LEFT SINGLE QUOTATION MARK")
RQ = unicodedata.lookup("RIGHT SINGLE QUOTATION MARK")

FIXTURE = Path(__file__).parent / "fixtures" / "eurlex_sample.html"
ART_5_1_A = (
    "(a) processed lawfully, fairly and in a transparent manner in relation to the data subject "
    f"({LQ}lawfulness, fairness and transparency{RQ});"
)


@pytest.fixture
def sample_text() -> str:
    return normalize(html_to_text(FIXTURE.read_text(encoding="utf-8")))


def test_point_letter_stays_on_the_same_line_as_its_text(sample_text: str) -> None:
    assert ART_5_1_A in sample_text.splitlines()


def test_numbered_paragraph_keeps_its_number(sample_text: str) -> None:
    assert "1. Personal data shall be:" in sample_text.splitlines()


def test_scripts_and_head_are_dropped(sample_text: str) -> None:
    assert "analytics" not in sample_text
    assert "EUR-Lex" not in sample_text  # the <title> lives in <head>


def test_non_breaking_spaces_become_ordinary_spaces(sample_text: str) -> None:
    assert NBSP not in sample_text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        pytest.param("e" + COMBINING_ACUTE, E_ACUTE + "\n", id="nfc-composes-accents"),
        pytest.param("  a \t b  ", "a b\n", id="whitespace-collapses"),
        pytest.param("a\n\n\nb", "a\nb\n", id="empty-lines-dropped"),
        pytest.param(f"1.{NBSP}{NBSP}{NBSP}Personal", "1. Personal\n", id="nbsp-collapses"),
    ],
)
def test_normalize(raw: str, expected: str) -> None:
    assert normalize(raw) == expected


@pytest.mark.parametrize("raw", ["e" + COMBINING_ACUTE + "  x", "a\n\n b ", f"{E_ACUTE}{NBSP}z"])
def test_normalize_is_idempotent(raw: str) -> None:
    once = normalize(raw)
    assert normalize(once) == once


def test_sha256_changes_with_one_character() -> None:
    a = sha256_hex(b"processed lawfully")
    b = sha256_hex(b"processed legally")
    assert len(a) == 64
    assert a != b


def test_prepare_writes_text_and_manifest(tmp_path: Path) -> None:
    text_path = tmp_path / "out.txt"
    manifest_path = tmp_path / "out.manifest.json"
    manifest = prepare(FIXTURE, text_path, manifest_path)
    text = text_path.read_text(encoding="utf-8")
    assert manifest["text_sha256"] == sha256_hex(text.encode("utf-8"))
    assert manifest["raw_sha256"] == sha256_hex(FIXTURE.read_bytes())
    assert manifest["normalization"] == NORMALIZATION
    assert json.loads(manifest_path.read_text(encoding="utf-8")) == manifest
