"""Download the public source documents into data/raw/.

The files are not committed to git; this script and ingest/sources.py are the source of truth.
Usage: python scripts/download_docs.py [--force]
"""

import sys
from pathlib import Path

import httpx

from ingest.sources import SOURCES, Source

RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"


def download(source: Source, target_dir: Path, client: httpx.Client, force: bool = False) -> Path:
    """Download one source unless it already exists. Returns the local path."""
    target = target_dir / source.filename
    if target.exists() and not force:
        print(f"skip      {source.filename} (already downloaded)")
        return target
    response = client.get(source.url)
    response.raise_for_status()
    target.write_bytes(response.content)
    print(f"download  {source.filename} ({len(response.content) // 1024} KB)")
    return target


def main() -> None:
    force = "--force" in sys.argv
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    with httpx.Client(follow_redirects=True, timeout=60) as client:
        for source in SOURCES:
            download(source, RAW_DIR, client, force=force)


if __name__ == "__main__":
    main()
