"""Find exact, unambiguous spans for hand annotation.

Usage (from the repo root):
    uv run python -m legal_eng_lab.spans 5 "processed lawfully, fairly"
"""

import json
import re
import sys
from pathlib import Path

from legal_eng_lab.corpus import TEXT_PATH


def article_bounds(text: str, article: int) -> tuple[int, int]:
    """Start and end offsets of one article: from its heading line to the next heading."""
    headings = list(re.finditer(rf"^Article {article}$", text, flags=re.MULTILINE))
    if len(headings) != 1:
        raise ValueError(f"expected one 'Article {article}' heading line, found {len(headings)}")
    start = headings[0].start()
    following = re.compile(r"^Article \d+$", flags=re.MULTILINE).search(text, headings[0].end())
    return start, following.start() if following else len(text)


def find_span(text: str, quote: str, within: tuple[int, int]) -> tuple[int, int]:
    """Offsets of quote inside text[within]. Zero or several matches is an error, never a guess."""
    lo, hi = within
    hits: list[int] = []
    i = text.find(quote, lo, hi)
    while i != -1:
        hits.append(i)
        i = text.find(quote, i + 1, hi)
    if not hits:
        raise ValueError(f"quote not found in {lo}:{hi}: {quote!r}")
    if len(hits) > 1:
        raise ValueError(f"quote is ambiguous: {len(hits)} matches at {hits}; quote more words")
    return hits[0], hits[0] + len(quote)


def main(argv: list[str]) -> None:
    article, quote = int(argv[1]), argv[2]
    text = Path(TEXT_PATH).read_text(encoding="utf-8")
    start, end = find_span(text, quote, article_bounds(text, article))
    print(json.dumps({"start": start, "end": end, "quote": quote}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv)
