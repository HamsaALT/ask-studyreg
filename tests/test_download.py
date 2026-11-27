import httpx

from ingest.sources import SOURCES, HeadingStyle, Source
from scripts.download_docs import download

SOURCE = Source("d", "D", "https://example.org/d.pdf", "d.pdf", "en", HeadingStyle.DECIMAL)


def client_returning(body: bytes, calls: list) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, content=body)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_download_saves_file(tmp_path):
    calls = []
    path = download(SOURCE, tmp_path, client=client_returning(b"%PDF-1.7", calls))
    assert path.read_bytes() == b"%PDF-1.7"
    assert calls == ["https://example.org/d.pdf"]


def test_download_skips_existing_file_unless_forced(tmp_path):
    (tmp_path / "d.pdf").write_bytes(b"old")
    calls = []
    client = client_returning(b"new", calls)
    download(SOURCE, tmp_path, client=client)
    assert (tmp_path / "d.pdf").read_bytes() == b"old" and calls == []
    download(SOURCE, tmp_path, client=client, force=True)
    assert (tmp_path / "d.pdf").read_bytes() == b"new"


def test_all_sources_have_unique_ids_and_filenames():
    assert len({s.doc_id for s in SOURCES}) == len({s.filename for s in SOURCES}) == len(SOURCES)
