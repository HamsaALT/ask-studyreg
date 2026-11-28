"""Split document lines into sections by heading, then into chunks small enough to embed.

The key rule: every chunk remembers which section it came from (number, title, page),
so the API can cite "Section 8.1, page 17" instead of just "somewhere in the PDF".
"""

import re
from collections.abc import Callable
from dataclasses import dataclass, field

from ingest.parse import Line
from ingest.sources import HeadingStyle, Source


@dataclass
class Section:
    label: str  # how the document itself names it: "8.1", "Section 8", "§ 12", "DSNSWCB131"
    title: str
    page: int | None = None
    anchor: str | None = None
    lines: list[Line] = field(default_factory=list)


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    index: int
    section: str
    section_title: str
    text: str
    page: int | None
    anchor: str | None

    def embedding_text(self, document_title: str) -> str:
        """Text to embed: the heading context helps retrieval match the right section."""
        return f"{document_title}\n{self.section} {self.section_title}\n{self.text}"


def _new_section(label: str, title: str, line: Line) -> Section:
    return Section(label=label, title=title, page=line.page, anchor=line.anchor)


# --- Table of contents -----------------------------------------------------

# Dotted leaders: "Exam aids ........ 9" or "Forord . . . . . 4"
_TOC_LINE = re.compile(r"(?:\.\s?){5,}\s*\d*\s*$")


def is_toc_line(text: str) -> bool:
    return bool(_TOC_LINE.search(text))


def _strip_leaders(text: str) -> str:
    return _TOC_LINE.sub("", text).strip()


# --- Decimal style: "8.", "8.1.", "8.3.1" ----------------------------------

_DECIMAL_HEADING = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(\S.*)$")
_APPENDIX_HEADING = re.compile(r"^(APPENDIX \d+)\s*[:.]?\s*(.*)$", re.IGNORECASE)
_FOOTNOTE_MARK = re.compile(r"(?<=[a-z])\d+$")  # "Project Modules6" -> "Project Modules"


def parse_toc(lines: list[Line]) -> tuple[dict[str, str], set[str]]:
    """Read the TOC: numbered entries, and unnumbered ones like 'DEFINITION OF CONCEPTS'."""
    numbered: dict[str, str] = {}
    unnumbered: set[str] = set()
    for line in lines:
        if not is_toc_line(line.text):
            continue
        entry = _strip_leaders(line.text)
        match = _DECIMAL_HEADING.match(entry)
        if match:
            numbered.setdefault(match.group(1), match.group(2))
        elif entry:
            unnumbered.add(entry.casefold())
    return numbered, unnumbered


def is_successor(previous: str | None, number: str) -> bool:
    """True if `number` can follow `previous`: 1.2 -> 1.2.1, 1.3 or 2."""
    new = [int(part) for part in number.split(".")]
    if previous is None:
        return new == [1]
    old = [int(part) for part in previous.split(".")]
    if new == old + [1]:
        return True
    return any(new == old[:k] + [old[k] + 1] for k in range(len(old)))


def _same_start(a: str, b: str, length: int = 25) -> bool:
    n = min(length, len(a), len(b))
    return n > 0 and a.casefold()[:n] == b.casefold()[:n]


def split_decimal(lines: list[Line]) -> list[Section]:
    """Numbered headings are checked against the TOC, so numbered lists and footnotes
    ("1. The date...", "4 This would include...") are not mistaken for sections."""
    toc, toc_unnumbered = parse_toc(lines)
    sections: list[Section] = []
    last_number: str | None = None

    for line in lines:
        if is_toc_line(line.text):
            continue
        heading = _decimal_heading(line.text, toc, last_number)
        if heading:
            last_number = heading[0]
            sections.append(_new_section(*heading, line))
            continue
        if sections:  # extra headings only after the numbered content has started
            appendix = _APPENDIX_HEADING.match(line.text)
            if appendix:
                sections.append(_new_section(appendix.group(1).title(), appendix.group(2), line))
                continue
            if line.text.casefold() in toc_unnumbered:
                sections.append(_new_section(line.text, "", line))
                continue
            sections[-1].lines.append(line)
        # Lines before the first heading (cover page, TOC) are dropped on purpose.
    return sections


def _decimal_heading(text: str, toc: dict[str, str], last: str | None) -> tuple[str, str] | None:
    match = _DECIMAL_HEADING.match(text)
    if not match:
        return None
    number, title = match.groups()
    title = _FOOTNOTE_MARK.sub("", title)
    if number in toc:
        return (number, title) if _same_start(title, toc[number]) else None
    # Not in the TOC (e.g. the TOC entry wrapped onto two lines): accept only the next
    # number, written "5. Title". Footnotes ("5 The meaning of...") have no dot.
    has_dot = text.startswith(number + ".")
    if has_dot and is_successor(last, number) and title[0].isupper() and len(text) < 100:
        return number, title
    return None


# --- Part/Section style: "Part 5: ...", "Section 8. ..." -------------------

_PART = re.compile(r"^Part (\d+):\s*(.+)$")
_SECTION = re.compile(r"^Section (\d+)\.\s*(.*)$")


def split_part_section(lines: list[Line]) -> list[Section]:
    """Each 'Section N.' becomes a section; its title is the enclosing 'Part'."""
    sections: list[Section] = []
    part_title = ""
    last_number = 0
    for line in lines:
        part = _PART.match(line.text)
        if part:
            part_title = f"Part {part.group(1)}: {part.group(2)}"
            continue
        section = _SECTION.match(line.text)
        if section and int(section.group(1)) == last_number + 1:
            last_number += 1
            sections.append(_new_section(f"Section {last_number}", part_title, line))
            if section.group(2):
                sections[-1].lines.append(Line(section.group(2), line.page, line.anchor))
            continue
        if sections:
            sections[-1].lines.append(line)
    return sections


# --- Paragraph style: "§ 12: Eksamensregler" -------------------------------

_PARAGRAPH = re.compile(r"^§\s*(\d+):\s*(.+)$")


def split_paragraph(lines: list[Line]) -> list[Section]:
    sections: list[Section] = []
    for line in lines:
        match = _PARAGRAPH.match(line.text)
        if match:
            sections.append(_new_section(f"§ {match.group(1)}", match.group(2), line))
        elif sections:
            sections[-1].lines.append(line)
    return sections


# --- Module style: one module per course, split into its main parts --------

_YEAR_LINE = re.compile(r"^\d{4}/\d{4}$")
_MODULE_CODE = re.compile(r"^Modulkode(?:\s+(\S+))?$")
_MODULE_PARTS = ("EKSAMEN", "FAKTA OM MODULET")
_PERSONAL_DATA_PREFIXES = ("Modulansvarlig",)  # staff names: not needed, so not stored


def split_modules(lines: list[Line]) -> list[Section]:
    """A module starts with an UPPERCASE title followed by a '2025/2026' line.

    Each module is split at EKSAMEN and FAKTA OM MODULET, so a question about the exam
    form lands on the exam part. All parts are labelled with the module code.
    """
    lines = [
        line
        for line in lines
        if not is_toc_line(line.text) and not line.text.startswith(_PERSONAL_DATA_PREFIXES)
    ]
    modules: list[tuple[str, list[Line]]] = []
    i = 0
    while i < len(lines):
        if i + 1 < len(lines) and _YEAR_LINE.match(lines[i + 1].text) and lines[i].text.isupper():
            title_lines = _pop_title_lines(modules, lines[i])
            modules.append((" ".join(t.text for t in title_lines).capitalize(), []))
            i += 2
            continue
        if modules:
            modules[-1][1].append(lines[i])
        i += 1
    return [part for title, body in modules for part in _module_parts(title, body)]


def _pop_title_lines(modules: list[tuple[str, list[Line]]], last: Line) -> list[Line]:
    """A long title wraps over two uppercase lines; the first one was already appended
    to the previous module's body, so take it back."""
    title = [last]
    if modules and modules[-1][1]:
        previous = modules[-1][1][-1]
        if previous.text.isupper() and previous.page == last.page:
            title.insert(0, modules[-1][1].pop())
    return title


def _module_code(body: list[Line]) -> str | None:
    """'Modulkode DSNSWCB131', or 'Modulkode' with the code on the next line (page break)."""
    for i, line in enumerate(body):
        match = _MODULE_CODE.match(line.text)
        if match:
            if match.group(1):
                return match.group(1)
            return body[i + 1].text if i + 1 < len(body) else None
    return None


def _module_parts(title: str, body: list[Line]) -> list[Section]:
    code = _module_code(body) or title
    start = body[0] if body else Line("")
    parts = [Section(label=code, title=title, page=start.page)]
    for line in body:
        if line.text in _MODULE_PARTS:
            parts.append(
                Section(label=code, title=f"{title} – {line.text.capitalize()}", page=line.page)
            )
        else:
            parts[-1].lines.append(line)
    return parts


# --- Size-limited windows --------------------------------------------------


def _split_long_line(line: Line, max_words: int) -> list[Line]:
    words = line.text.split()
    return [
        Line(" ".join(words[i : i + max_words]), line.page, line.anchor)
        for i in range(0, len(words), max_words)
    ]


def windows(lines: list[Line], max_words: int, overlap_words: int) -> list[list[Line]]:
    """Group lines into windows of at most `max_words` words. Consecutive windows share
    up to `overlap_words` words of trailing lines, so a rule split across the boundary
    is still found in one piece."""
    pieces = [piece for line in lines for piece in _split_long_line(line, max_words)]
    result: list[list[Line]] = []
    current: list[Line] = []
    words = 0
    for piece in pieces:
        n = len(piece.text.split())
        if current and words + n > max_words:
            result.append(current)
            current = _overlap_tail(current, overlap_words, max_words - n)
            words = sum(len(line.text.split()) for line in current)
        current.append(piece)
        words += n
    if current:
        result.append(current)
    return result


def _overlap_tail(lines: list[Line], overlap_words: int, room: int) -> list[Line]:
    tail: list[Line] = []
    words = 0
    for line in reversed(lines):
        n = len(line.text.split())
        if words + n > min(overlap_words, room):
            break
        tail.insert(0, line)
        words += n
    return tail


# --- Entry point -----------------------------------------------------------

SPLITTERS: dict[HeadingStyle, Callable[[list[Line]], list[Section]]] = {
    HeadingStyle.DECIMAL: split_decimal,
    HeadingStyle.PART_SECTION: split_part_section,
    HeadingStyle.PARAGRAPH: split_paragraph,
    HeadingStyle.MODULE: split_modules,
}


# Fragments like "Papers" (the wrapped end of a heading) only add noise to search.
# The shortest real section is 4 words ("Uddannelsen udbydes i København.").
MIN_CHUNK_WORDS = 3


def chunk_document(
    source: Source, lines: list[Line], max_words: int = 300, overlap_words: int = 50
) -> list[Chunk]:
    chunks: list[Chunk] = []
    for section in SPLITTERS[source.heading_style](lines):
        for window in windows(section.lines, max_words, overlap_words):
            if sum(len(line.text.split()) for line in window) < MIN_CHUNK_WORDS:
                continue
            chunks.append(
                Chunk(
                    doc_id=source.doc_id,
                    index=len(chunks),
                    section=section.label,
                    section_title=section.title,
                    text="\n".join(line.text for line in window),
                    page=window[0].page if window[0].page is not None else section.page,
                    anchor=section.anchor,
                )
            )
    return chunks
