"""Store documents and chunk embeddings in PostgreSQL with pgvector."""

from collections.abc import Sequence
from dataclasses import dataclass

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from ingest.chunk import Chunk
from ingest.sources import Source


def connect(database_url: str) -> psycopg.Connection:
    conn = psycopg.connect(database_url)
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.commit()
    register_vector(conn)  # lets psycopg send/receive the `vector` type
    return conn


def create_schema(conn: psycopg.Connection, dim: int) -> None:
    """Create tables if missing. `dim` must match the embedding model (768 for e5-base)."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS documents (
            doc_id      text PRIMARY KEY,
            title       text NOT NULL,
            url         text NOT NULL,
            language    text NOT NULL,
            ingested_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS chunks (
            id            bigserial PRIMARY KEY,
            doc_id        text NOT NULL REFERENCES documents (doc_id) ON DELETE CASCADE,
            chunk_index   integer NOT NULL,
            section       text NOT NULL,
            section_title text NOT NULL,
            page          integer,
            url           text NOT NULL,
            content       text NOT NULL,
            embedding     vector({int(dim)}) NOT NULL,
            UNIQUE (doc_id, chunk_index)
        )
        """
    )
    # HNSW: an approximate nearest-neighbour index, so search stays fast as data grows.
    conn.execute(
        "CREATE INDEX IF NOT EXISTS chunks_embedding_idx "
        "ON chunks USING hnsw (embedding vector_cosine_ops)"
    )
    conn.commit()


def chunk_url(source: Source, chunk: Chunk) -> str:
    """Deep link for a citation: PDF page (#page=N) or HTML section anchor."""
    if source.kind == "html" and chunk.anchor:
        return f"{source.url}#{chunk.anchor}"
    if source.kind == "pdf" and chunk.page:
        return f"{source.url}#page={chunk.page}"
    return source.url


def replace_document(
    conn: psycopg.Connection,
    source: Source,
    chunks: Sequence[Chunk],
    embeddings: Sequence[Sequence[float]],
) -> None:
    """Replace all chunks of one document in a single transaction (re-running is safe)."""
    if len(chunks) != len(embeddings):
        raise ValueError("chunks and embeddings must have the same length")
    with conn.transaction():
        conn.execute(
            """
            INSERT INTO documents (doc_id, title, url, language) VALUES (%s, %s, %s, %s)
            ON CONFLICT (doc_id) DO UPDATE
            SET title = EXCLUDED.title, url = EXCLUDED.url,
                language = EXCLUDED.language, ingested_at = now()
            """,
            (source.doc_id, source.title, source.url, source.language),
        )
        conn.execute("DELETE FROM chunks WHERE doc_id = %s", (source.doc_id,))
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO chunks (doc_id, chunk_index, section, section_title, page, url,
                                    content, embedding)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                [
                    (
                        source.doc_id,
                        chunk.index,
                        chunk.section,
                        chunk.section_title,
                        chunk.page,
                        chunk_url(source, chunk),
                        chunk.text,
                        Vector(list(embedding)),
                    )
                    for chunk, embedding in zip(chunks, embeddings, strict=True)
                ],
            )


@dataclass(frozen=True)
class SearchHit:
    doc_id: str
    section: str
    section_title: str
    page: int | None
    url: str
    content: str
    similarity: float


def search(
    conn: psycopg.Connection, query_embedding: Sequence[float], k: int = 5
) -> list[SearchHit]:
    """Return the k chunks closest to the query (cosine similarity, 1 = identical)."""
    rows = conn.execute(
        """
        SELECT doc_id, section, section_title, page, url, content,
               1 - (embedding <=> %s) AS similarity
        FROM chunks
        ORDER BY embedding <=> %s
        LIMIT %s
        """,
        (Vector(list(query_embedding)), Vector(list(query_embedding)), k),
    ).fetchall()
    return [SearchHit(*row) for row in rows]
