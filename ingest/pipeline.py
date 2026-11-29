"""Ingestion pipeline: parse -> chunk -> embed -> store, one document at a time."""

from pathlib import Path

import psycopg

from api.config import Settings
from ingest.chunk import Chunk, chunk_document
from ingest.embed import Embedder
from ingest.parse import parse_source
from ingest.sources import Source
from ingest.store import replace_document

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def build_chunks(source: Source, settings: Settings, raw_dir: Path = RAW_DIR) -> list[Chunk]:
    path = raw_dir / source.filename
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing. Run: python scripts/download_docs.py")
    return chunk_document(
        source,
        parse_source(source, raw_dir),
        max_words=settings.chunk_max_words,
        overlap_words=settings.chunk_overlap_words,
    )


def ingest_source(
    source: Source,
    chunks: list[Chunk],
    embedder: Embedder,
    conn: psycopg.Connection,
) -> None:
    embeddings = embedder.embed_passages([chunk.embedding_text(source.title) for chunk in chunks])
    replace_document(conn, source, chunks, embeddings)
