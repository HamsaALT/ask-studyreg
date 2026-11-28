"""Chunking must keep section numbers. Each test uses a small sample that copies the
structure (and the traps) of one real source document."""

import pytest

from ingest.chunk import (
    chunk_document,
    is_successor,
    is_toc_line,
    split_decimal,
    split_modules,
    split_paragraph,
    split_part_section,
    windows,
)
from ingest.parse import Line
from ingest.sources import HeadingStyle, Source


def to_lines(text: str, page: int = 1) -> list[Line]:
    return [Line(row.strip(), page) for row in text.strip().splitlines() if row.strip()]


def by_label(sections):
    return {section.label: section for section in sections}


# --- Decimal (Examination Policies and Procedures) -------------------------

EXAM_POLICIES = """
TABLE OF CONTENTS
1. HOLDING AND TAKING EXAMS ............................ 4
1.1. Scheduling and announcing time and place for exams........ 4
2. LEARNING OBJECTIVES, EXAMINATION ASSIGNMENTS AND EXAMINATION PAPERS
.......................................................... 14
2.1. Learning Objectives .................................. 14
8. RE-EXAMS AND MAKE-UP EXAMS ........................... 17
8.1. Number of Examination Attempts etc. .................. 17
DEFINITION OF CONCEPTS ................................... 22
1. Holding and taking exams
AAU conducts exams in order to assess the student's qualifications.
1.1. Scheduling and announcing time and place for exams
The following must be announced:
1. The date the assessment will be disclosed (cf. Section 7.2)
8. The necessary and permitted exam aids
2 The meaning of the concept of 'course modules' is defined in the glossary.
2. Learning Objectives, Examination Assignments and Examination
2.1. Learning Objectives6
Assessment is made on the basis of the learning objectives.
8. Re-exams and Make-up Exams
8.1. Number of Examination Attempts etc.
A student has the right to a total of three examination attempts.
Definition of concepts
Project modules: work done by a project group.
APPENDIX 2: Aalborg University Evaluation Criteria
The grade 12 is given for the excellent performance.
"""


@pytest.fixture
def exam_sections():
    return split_decimal(to_lines(EXAM_POLICIES))


def test_decimal_keeps_section_numbers_and_titles(exam_sections):
    sections = by_label(exam_sections)
    assert sections["8.1"].title == "Number of Examination Attempts etc."
    assert "three examination attempts" in sections["8.1"].lines[0].text


def test_decimal_numbered_list_items_are_not_headings(exam_sections):
    body = [line.text for line in by_label(exam_sections)["1.1"].lines]
    assert "1. The date the assessment will be disclosed (cf. Section 7.2)" in body
    assert "8. The necessary and permitted exam aids" in body


def test_decimal_footnote_is_not_a_heading(exam_sections):
    # "2 The meaning..." is a footnote (no dot); "2. Learning..." is the real section 2,
    # found even though its TOC entry wrapped onto two lines.
    assert by_label(exam_sections)["2"].title.startswith("Learning Objectives")
    assert any("glossary" in line.text for line in by_label(exam_sections)["1.1"].lines)


def test_decimal_strips_footnote_marks_from_titles(exam_sections):
    assert by_label(exam_sections)["2.1"].title == "Learning Objectives"


def test_decimal_skips_toc_and_cover(exam_sections):
    all_text = " ".join(line.text for s in exam_sections for line in s.lines)
    assert "....." not in all_text
    assert "TABLE OF CONTENTS" not in all_text
    assert exam_sections[0].label == "1"


def test_decimal_unnumbered_toc_entries_and_appendices_become_sections(exam_sections):
    sections = by_label(exam_sections)
    assert "Project modules" in sections["Definition of concepts"].lines[0].text
    assert sections["Appendix 2"].title == "Aalborg University Evaluation Criteria"


def test_is_toc_line():
    assert is_toc_line("3.3. Exam aids ........................ 9")
    assert is_toc_line("§ 1: Forord . . . . . . . . . . . . . 4")
    assert not is_toc_line("A student has three attempts.")


@pytest.mark.parametrize(
    ("previous", "number", "expected"),
    [
        (None, "1", True),
        (None, "2", False),
        ("1.2", "1.2.1", True),
        ("1.2", "1.3", True),
        ("1.2", "2", True),
        ("1.2", "1.4", False),
        ("1.2", "1", False),
        ("9.2", "12", False),
    ],
)
def test_is_successor(previous, number, expected):
    assert is_successor(previous, number) is expected


# --- Part/Section (Joint rules for course and exam registration) -----------

REGISTRATION_RULES = """
Joint rules for course and exam registration at Aalborg University
Part 1: Background and scope
Section 1. Rules for course and exam registration are established pursuant to:
1) Ministerial Order no. 2285
Section 2. These rules apply to ordinary full-time students.
Part 5: Registration for re-examination (due to illness)
Section 3. The student has 3 attempts to pass an examination, see, however, subsection (2).
(2) The student has only two attempts to pass the Commencement of Studies Exam.
Section 8. A wrapped line that happens to start like a section heading.
"""


def test_part_section_uses_section_number_and_part_title():
    sections = by_label(split_part_section(to_lines(REGISTRATION_RULES)))
    assert sections["Section 3"].title == "Part 5: Registration for re-examination (due to illness)"
    assert sections["Section 1"].title == "Part 1: Background and scope"


def test_part_section_keeps_heading_sentence_and_subsections_in_the_section():
    texts = [
        line.text
        for line in by_label(split_part_section(to_lines(REGISTRATION_RULES)))["Section 3"].lines
    ]
    assert texts[0].startswith("The student has 3 attempts")
    assert any(text.startswith("(2) The student has only two attempts") for text in texts)


def test_part_section_ignores_out_of_order_section_numbers():
    sections = split_part_section(to_lines(REGISTRATION_RULES))
    assert [s.label for s in sections] == ["Section 1", "Section 2", "Section 3"]


# --- Paragraph (curriculum HTML) -------------------------------------------


def test_paragraph_style_keeps_number_title_and_anchor():
    lines = [
        Line("§ 12: Eksamensregler", anchor="12:_Eksamensregler"),
        Line("Eksamensreglerne fremgår af eksamensordningen.", anchor="12:_Eksamensregler"),
    ]
    (section,) = split_paragraph(lines)
    assert (section.label, section.title, section.anchor) == (
        "§ 12",
        "Eksamensregler",
        "12:_Eksamensregler",
    )


# --- Modules (module descriptions PDF) -------------------------------------

MODULES_PAGE_3 = """
ANALYSE & PROBLEMFORMULERING
2025/2026
FORMÅL
At den studerende opnår færdigheder i problemorienteret projektarbejde.
EKSAMEN
Prøveform Mundtlig pba. projekt
FAKTA OM MODULET
Modulkode DSNSWCB131
Modulansvarlig Some Person
"""
MODULES_PAGE_5 = """
DESIGN OG EVALUERING AF
BRUGERGRÆNSEFLADER
2025/2026
FORMÅL
Brugercentreret design.
FAKTA OM MODULET
Modulkode
DSNSWCB234
"""


@pytest.fixture
def module_sections():
    return split_modules(to_lines(MODULES_PAGE_3, page=3) + to_lines(MODULES_PAGE_5, page=5))


def test_modules_are_labelled_with_module_code_and_split_into_parts(module_sections):
    titles = [(s.label, s.title) for s in module_sections[:3]]
    assert titles == [
        ("DSNSWCB131", "Analyse & problemformulering"),
        ("DSNSWCB131", "Analyse & problemformulering – Eksamen"),
        ("DSNSWCB131", "Analyse & problemformulering – Fakta om modulet"),
    ]


def test_modules_exam_part_contains_exam_form(module_sections):
    assert module_sections[1].lines[0].text == "Prøveform Mundtlig pba. projekt"


def test_modules_wrapped_title_and_code_on_next_line(module_sections):
    labels = {(s.label, s.title) for s in module_sections}
    assert ("DSNSWCB234", "Design og evaluering af brugergrænseflader") in labels


def test_modules_drop_staff_names(module_sections):
    all_text = " ".join(line.text for s in module_sections for line in s.lines)
    assert "Some Person" not in all_text


# --- Windows and full chunks -----------------------------------------------


def words(n: int, word: str = "w") -> Line:
    return Line(" ".join([word] * n), page=1)


def test_windows_respect_max_words():
    result = windows([words(40) for _ in range(10)], max_words=100, overlap_words=0)
    assert all(sum(len(line.text.split()) for line in window) <= 100 for window in result)
    assert sum(len(window) for window in result) == 10


def test_windows_overlap_repeats_trailing_lines():
    lines = [words(30, f"l{i}") for i in range(4)]
    first, second = windows(lines, max_words=60, overlap_words=30)[:2]
    assert first[-1] == second[0]


def test_windows_split_a_single_very_long_line():
    result = windows([words(250)], max_words=100, overlap_words=0)
    assert [len(w[0].text.split()) for w in result] == [100, 100, 50]


def test_chunk_document_every_chunk_keeps_its_section():
    source = Source(
        "doc", "Doc", "https://example.org/doc.pdf", "doc.pdf", "en", HeadingStyle.DECIMAL
    )
    long_section = "\n".join(f"Rule sentence number {i} about exams." for i in range(80))
    text = f"1. First\n{long_section}\n2. Second\nA short rule here."
    chunks = chunk_document(source, to_lines(text, page=7), max_words=100, overlap_words=10)
    assert len(chunks) > 2
    assert {c.section for c in chunks} == {"1", "2"}
    assert [c.index for c in chunks] == list(range(len(chunks)))
    assert all(c.page == 7 and c.doc_id == "doc" for c in chunks)
    assert chunks[-1].section_title == "Second"


def test_chunk_document_drops_tiny_fragments_but_keeps_short_sections():
    source = Source("doc", "Doc", "u", "doc.pdf", "en", HeadingStyle.DECIMAL)
    text = "1. Learning Objectives and Examination\nPapers\n2. Campus\nHeld in Copenhagen."
    chunks = chunk_document(source, to_lines(text))
    assert [c.section for c in chunks] == ["2"]


def test_embedding_text_includes_document_and_section_context():
    source = Source("doc", "Doc", "u", "doc.pdf", "en", HeadingStyle.DECIMAL)
    (chunk,) = chunk_document(source, to_lines("1. Exams\nYou have three attempts."))
    assert (
        chunk.embedding_text("Exam Policies") == "Exam Policies\n1 Exams\nYou have three attempts."
    )
