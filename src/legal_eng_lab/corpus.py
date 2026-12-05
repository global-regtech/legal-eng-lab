"""Turn the EUR-Lex HTML of a regulation into normalized, fingerprinted text.

data/raw/ keeps the downloaded HTML untouched. This module derives the text that every
character offset in the project refers to, plus a manifest recording how it was made.
"""

import hashlib
import json
import unicodedata
from html.parser import HTMLParser
from pathlib import Path

NORMALIZATION = "html-text:v1+NFC+ws-collapse:v1"

_BLOCK_TAGS = {"p", "div", "br", "tr", "table", "li", "h1", "h2", "h3", "h4", "h5", "h6"}
_CELL_TAGS = {"td", "th"}
_SKIP_TAGS = {"head", "script", "style"}


class _TextExtractor(HTMLParser):
    """Collects visible text. Block elements become line breaks; table cells sit side by side."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self._skip_depth = 0
        self._cell_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _SKIP_TAGS:
            self._skip_depth += 1
            return
        self._boundary(tag)
        if tag in _CELL_TAGS:
            self._cell_depth += 1

    def handle_endtag(self, tag: str) -> None:
        if tag in _SKIP_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if tag in _CELL_TAGS:
            self._cell_depth = max(0, self._cell_depth - 1)
            self.parts.append(" ")
        self._boundary(tag)

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0:
            # Line breaks in the HTML source are layout, not text: only block tags break lines.
            self.parts.append(data.replace("\r", " ").replace("\n", " "))

    def _boundary(self, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            # Inside a table cell, a <p> must not split "(a)" from its text.
            self.parts.append(" " if self._cell_depth else "\n")


def html_to_text(html: str) -> str:
    """Extract visible text from HTML, one block per line (not yet normalized)."""
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    return "".join(parser.parts)


def normalize(text: str) -> str:
    """NFC, collapse every run of whitespace to one space, drop empty lines.

    Idempotent: normalize(normalize(x)) == normalize(x).
    """
    text = unicodedata.normalize("NFC", text)
    lines = (" ".join(line.split()) for line in text.split("\n"))
    body = "\n".join(line for line in lines if line)
    return body + "\n" if body else ""  # an empty document stays empty (found by Hypothesis)


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---- The GDPR source. Edit RETRIEVED_ON to the day you downloaded the file. ----
RAW_PATH = Path("data/raw/gdpr_2016-679_oj_en.html")
TEXT_PATH = Path("data/derived/gdpr_2016-679_oj_en.txt")
MANIFEST_PATH = Path("data/derived/gdpr_2016-679_oj_en.manifest.json")
ELI = "eli/reg/2016/679/oj"
VERSION_DATE = "2016-05-04"
SOURCE_URL = "https://eur-lex.europa.eu/legal-content/EN/TXT/HTML/?uri=CELEX:32016R0679"
RETRIEVED_ON = "2026-11-28"


def prepare(raw_path: Path, text_path: Path, manifest_path: Path) -> dict[str, str | int]:
    raw_bytes = raw_path.read_bytes()
    text = normalize(html_to_text(raw_bytes.decode("utf-8")))
    text_path.write_text(text, encoding="utf-8", newline="\n")
    manifest: dict[str, str | int] = {
        "eli": ELI,
        "version_date": VERSION_DATE,
        "source_url": SOURCE_URL,
        "retrieved_on": RETRIEVED_ON,
        "raw_sha256": sha256_hex(raw_bytes),
        "text_sha256": sha256_hex(text.encode("utf-8")),
        "normalization": NORMALIZATION,
        "char_count": len(text),
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(json.dumps(prepare(RAW_PATH, TEXT_PATH, MANIFEST_PATH), indent=2))
