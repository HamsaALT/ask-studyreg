"""Checks against the real downloaded documents (run `python scripts/download_docs.py` first).

Marked integration because CI has no downloads. These catch regressions the small samples
in test_chunk.py can miss: a changed PDF layout, a new header, a lost section.
"""

import pytest

from api.config import get_settings
from ingest.pipeline import RAW_DIR, build_chunks
from ingest.sources import SOURCES

pytestmark = pytest.mark.integration

SOURCES_BY_ID = {source.doc_id: source for source in SOURCES}


def chunks_for(doc_id: str):
    source = SOURCES_BY_ID[doc_id]
    if not (RAW_DIR / source.filename).exists():
        pytest.skip(f"{source.filename} not downloaded")
    return build_chunks(source, get_settings())


def sections_of(doc_id: str) -> dict[str, str]:
    return {c.section: c.section_title for c in chunks_for(doc_id)}


def test_exam_policies_sections():
    sections = sections_of("exam-policies-2023")
    assert sections["8.1"] == "Number of Examination Attempts etc."
    assert sections["3.5"] == "Exam cheating"
    assert "Appendix 2" in sections


def test_exam_policies_attempts_rule_is_on_page_17():
    chunk = next(c for c in chunks_for("exam-policies-2023") if c.section == "8.1")
    assert chunk.page == 17
    assert "three examination attempts" in chunk.text


def test_registration_rules_has_all_22_sections():
    labels = [c.section for c in chunks_for("registration-rules-2022")]
    assert list(dict.fromkeys(labels)) == [f"Section {n}" for n in range(1, 23)]


def test_curriculum_has_all_21_paragraphs():
    labels = list(dict.fromkeys(c.section for c in chunks_for("curriculum-bsc-software-2025-cph")))
    assert labels == [f"§ {n}" for n in range(1, 22)]


def test_every_module_has_a_module_code():
    for chunk in chunks_for("modules-bsc-software-2025-cph"):
        assert " " not in chunk.section, f"missing module code: {chunk.section}"


def test_no_staff_names_and_no_toc_in_any_chunk():
    for doc_id in SOURCES_BY_ID:
        for chunk in chunks_for(doc_id):
            assert "Modulansvarlig" not in chunk.text
            assert "Responsible for the document" not in chunk.text
            assert "......" not in chunk.text and ". . . . ." not in chunk.text


def test_chunks_fit_the_embedding_model():
    max_words = get_settings().chunk_max_words
    for doc_id in SOURCES_BY_ID:
        assert all(len(c.text.split()) <= max_words for c in chunks_for(doc_id))
