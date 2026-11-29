"""Store tests: URL building runs everywhere; the database tests need `docker compose up`."""

import pytest

from api.config import get_settings
from ingest.chunk import Chunk
from ingest.sources import HeadingStyle, Source
from ingest.store import chunk_url

PDF = Source(
    "test-pdf", "Test PDF", "https://example.org/rules.pdf", "rules.pdf", "en", HeadingStyle.DECIMAL
)
HTML = Source(
    "test-html", "Test HTML", "https://example.org/cur", "cur.html", "da", HeadingStyle.PARAGRAPH
)


def make_chunk(
    index: int, page: int | None = 3, anchor: str | None = None, doc_id: str = "test-pdf"
):
    return Chunk(doc_id, index, f"{index}.1", f"Title {index}", f"text {index}", page, anchor)


def test_chunk_url_links_to_pdf_page():
    assert chunk_url(PDF, make_chunk(0, page=17)) == "https://example.org/rules.pdf#page=17"


def test_chunk_url_links_to_html_anchor():
    chunk = make_chunk(0, page=None, anchor="12:_Eksamensregler")
    assert chunk_url(HTML, chunk) == "https://example.org/cur#12:_Eksamensregler"


def test_chunk_url_falls_back_to_document_url():
    assert chunk_url(PDF, make_chunk(0, page=None)) == PDF.url


def one_hot(position: int, dim: int) -> list[float]:
    vector = [0.0] * dim
    vector[position] = 1.0
    return vector


@pytest.fixture
def conn():
    from ingest.store import connect, create_schema

    settings = get_settings()
    with connect(settings.database_url) as connection:
        create_schema(connection, settings.embedding_dim)
        yield connection
        connection.execute("DELETE FROM documents WHERE doc_id = %s", (PDF.doc_id,))
        connection.commit()


@pytest.mark.integration
def test_replace_document_is_idempotent(conn):
    from ingest.store import replace_document

    dim = get_settings().embedding_dim
    chunks = [make_chunk(i) for i in range(3)]
    vectors = [one_hot(i, dim) for i in range(3)]
    replace_document(conn, PDF, chunks, vectors)
    replace_document(conn, PDF, chunks, vectors)  # second run must not duplicate
    (count,) = conn.execute(
        "SELECT count(*) FROM chunks WHERE doc_id = %s", (PDF.doc_id,)
    ).fetchone()
    assert count == 3


@pytest.mark.integration
def test_search_returns_nearest_chunk_with_citation_fields(conn):
    from ingest.store import replace_document, search

    dim = get_settings().embedding_dim
    replace_document(
        conn, PDF, [make_chunk(i) for i in range(3)], [one_hot(i, dim) for i in range(3)]
    )
    hits = [h for h in search(conn, one_hot(2, dim), k=10) if h.doc_id == PDF.doc_id]
    best = hits[0]
    assert (best.section, best.page, best.url) == ("2.1", 3, "https://example.org/rules.pdf#page=3")
    assert best.similarity == pytest.approx(1.0)
