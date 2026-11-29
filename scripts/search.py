"""Try retrieval from the command line (no LLM involved yet).

Usage: python scripts/search.py "hvor mange eksamensforsøg har jeg?" [-k 5]
"""

import argparse

from api.config import get_settings
from ingest.embed import E5Embedder
from ingest.store import connect, search


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("-k", type=int, default=5)
    args = parser.parse_args()

    settings = get_settings()
    embedder = E5Embedder(settings.embedding_model)
    with connect(settings.database_url) as conn:
        hits = search(conn, embedder.embed_query(args.question), k=args.k)
    for hit in hits:
        page = f", p. {hit.page}" if hit.page else ""
        snippet = " ".join(hit.content.split())[:110]
        print(f"{hit.similarity:.3f}  {hit.doc_id} | {hit.section} {hit.section_title[:45]}{page}")
        print(f"       {snippet}")


if __name__ == "__main__":
    main()
