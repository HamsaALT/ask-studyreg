"""Turn raw PDF and HTML files into a flat list of text lines that remember where they came from."""

import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from bs4 import BeautifulSoup, Tag
from pypdf import PdfReader

from ingest.sources import Source


@dataclass(frozen=True)
class Line:
    """One line of document text plus its location (PDF page or HTML anchor)."""

    text: str
    page: int | None = None
    anchor: str | None = None


_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    """Unify Unicode (e.g. the 'ﬁ' ligature becomes 'fi') and collapse whitespace."""
    return _WHITESPACE.sub(" ", unicodedata.normalize("NFKC", text)).strip()


# --- PDF -------------------------------------------------------------------


def parse_pdf(path: Path) -> list[Line]:
    reader = PdfReader(path)
    pages = [page.extract_text() or "" for page in reader.pages]
    return merge_lone_bullets(remove_running_headers(lines_from_pages(pages)))


def lines_from_pages(pages: list[str]) -> list[Line]:
    """Split each page's text into non-empty lines, numbering pages from 1."""
    lines: list[Line] = []
    for number, page_text in enumerate(pages, start=1):
        for raw in page_text.splitlines():
            text = normalize(raw)
            if text:
                lines.append(Line(text, page=number))
    return lines


def remove_running_headers(lines: list[Line], min_share: float = 0.6) -> list[Line]:
    """Drop bare page numbers and lines that repeat on most pages (headers/footers)."""
    page_count = len({line.page for line in lines})
    pages_per_text = Counter(text for text, _page in {(line.text, line.page) for line in lines})
    repeated = (
        {text for text, n in pages_per_text.items() if n >= min_share * page_count}
        if page_count >= 3
        else set()
    )
    return [line for line in lines if line.text not in repeated and not line.text.isdigit()]


_BULLETS = {"•", "-", "–", "●"}


def merge_lone_bullets(lines: list[Line]) -> list[Line]:
    """PDF extraction sometimes puts a bullet on its own line; join it with the next line."""
    merged: list[Line] = []
    pending_bullet = False
    for line in lines:
        if line.text in _BULLETS:
            pending_bullet = True
            continue
        if pending_bullet:
            line = Line(f"• {line.text}", line.page, line.anchor)
            pending_bullet = False
        merged.append(line)
    return merged


# --- HTML ------------------------------------------------------------------


def parse_html(html: str | bytes, container_id: str = "study") -> list[Line]:
    """Extract the curriculum text. Each <h2> becomes a '§ N: Title' line with its anchor."""
    soup = BeautifulSoup(html, "html.parser")
    container = soup.find(id=container_id)
    if not isinstance(container, Tag):
        raise ValueError(f"No element with id={container_id!r} found")

    lines: list[Line] = []
    anchor: str | None = None
    for element in container.children:
        if not isinstance(element, Tag) or element.name == "h1":
            continue
        if element.name == "h2":
            anchor = str(element.get("id") or "") or None
            lines.append(Line("§ " + normalize(element.get_text(" ")), anchor=anchor))
        else:
            lines.extend(Line(text, anchor=anchor) for text in _block_lines(element))
    return lines


def _block_lines(element: Tag) -> list[str]:
    """One line per paragraph, list item or table row."""
    if element.name == "table":
        rows = (
            " | ".join(
                c for c in (normalize(td.get_text(" ")) for td in tr.find_all(["td", "th"])) if c
            )
            for tr in element.find_all("tr")
        )
        return [row for row in rows if row]
    if element.name in ("ul", "ol"):
        items = (normalize(li.get_text(" ")) for li in element.find_all("li"))
        return [f"• {item}" for item in items if item]
    if element.name == "p":
        text = normalize(element.get_text(" "))
        return [text] if text else []
    return [t for t in (normalize(raw) for raw in element.get_text("\n").splitlines()) if t]


# --- Dispatch --------------------------------------------------------------


def parse_source(source: Source, raw_dir: Path) -> list[Line]:
    path = raw_dir / source.filename
    if source.kind == "html":
        return parse_html(path.read_bytes())
    return parse_pdf(path)
