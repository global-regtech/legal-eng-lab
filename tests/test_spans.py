import pytest

from legal_eng_lab.spans import article_bounds, find_span

TEXT = (
    "Article 4\n"
    "See Article 5 on accuracy.\n"
    "Article 5\n"
    "(d) accurate and, where necessary, kept up to date (accuracy);\n"
    "Article 6\n"
    "Processing shall be lawful only if\n"
)


def test_article_bounds_cover_heading_to_next_heading() -> None:
    lo, hi = article_bounds(TEXT, 5)
    assert TEXT[lo:hi].startswith("Article 5\n")
    assert TEXT[hi:].startswith("Article 6\n")


def test_mention_inside_a_sentence_is_not_a_heading() -> None:
    lo, _ = article_bounds(TEXT, 5)
    assert TEXT.index("See Article 5") < lo


def test_scope_makes_a_quote_unique() -> None:
    # "accuracy" appears in Art. 4 and Art. 5; searching Art. 5 only finds one.
    start, end = find_span(TEXT, "accuracy", article_bounds(TEXT, 5))
    assert TEXT[start:end] == "accuracy"
    assert start > TEXT.index("Article 5")


@pytest.mark.parametrize(
    ("quote", "message"),
    [
        pytest.param("kept up to date always", "not found", id="not-in-text"),
        pytest.param("accura", "ambiguous", id="two-matches"),
    ],
)
def test_bad_quote_is_refused(quote: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        find_span(TEXT, quote, article_bounds(TEXT, 5))


def test_missing_article_is_refused() -> None:
    with pytest.raises(ValueError, match="found 0"):
        article_bounds(TEXT, 9)
