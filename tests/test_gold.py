"""The gold set must be valid against the exact source text, and that text must be reproducible."""

from pathlib import Path


from legal_eng_lab.models import Obligation
from legal_eng_lab.spans import article_bounds

ROOT = Path(__file__).parents[1]
RAW = ROOT / "data/raw/gdpr_2016-679_oj_en.html"
TEXT = ROOT / "data/derived/gdpr_2016-679_oj_en.txt"
MANIFEST = ROOT / "data/derived/gdpr_2016-679_oj_en.manifest.json"
GOLD = ROOT / "gold/art5.jsonl"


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
