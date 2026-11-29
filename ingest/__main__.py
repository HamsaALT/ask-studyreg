"""Command line: python -m ingest [--dry-run] [--only DOC_ID] [--show N]"""

import argparse
import time

from api.config import get_settings
from ingest.chunk import Chunk
from ingest.pipeline import build_chunks, ingest_source
from ingest.sources import SOURCES


def _print_preview(chunks: list[Chunk], n: int) -> None:
    for chunk in chunks[:n]:
        page = f", p. {chunk.page}" if chunk.page else ""
        first_line = chunk.text.splitlines()[0][:80] if chunk.text else ""
        print(
            f"    [{chunk.index}] {chunk.section} {chunk.section_title[:50]}{page} | {first_line}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest the source documents into pgvector.")
    parser.add_argument("--dry-run", action="store_true", help="parse and chunk only")
    parser.add_argument("--only", help="ingest a single doc_id")
    parser.add_argument("--show", type=int, default=0, help="print the first N chunks per document")
    args = parser.parse_args()

    settings = get_settings()
    sources = [s for s in SOURCES if args.only in (None, s.doc_id)]
    if not sources:
        parser.error(f"unknown doc_id: {args.only}")

    plan = [(source, build_chunks(source, settings)) for source in sources]
    for source, chunks in plan:
        sizes = [len(c.text.split()) for c in chunks]
        print(
            f"{source.doc_id}: {len(chunks)} chunks, "
            f"{len({c.section for c in chunks})} sections, max {max(sizes, default=0)} words"
        )
        _print_preview(chunks, args.show)
    if args.dry_run:
        return

    # Heavy imports only when we really embed and store.
    from ingest.embed import E5Embedder
    from ingest.store import connect, create_schema

    print(f"Loading embedding model {settings.embedding_model} ...")
    embedder = E5Embedder(settings.embedding_model)
    with connect(settings.database_url) as conn:
        create_schema(conn, settings.embedding_dim)
        for source, chunks in plan:
            started = time.perf_counter()
            ingest_source(source, chunks, embedder, conn)
            print(f"stored {source.doc_id} ({time.perf_counter() - started:.1f}s)")


if __name__ == "__main__":
    main()
