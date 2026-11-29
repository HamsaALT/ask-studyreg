# ask-studyreg

A chatbot that answers students' questions about study regulations and exam rules
(starting with AAU Software Engineering) using retrieval-augmented generation (RAG).
Every answer cites the exact section it comes from, and it says "I don't know" when
the documents don't cover the question.

> **Status:** milestone 2 of 7: documents are parsed, chunked by section, embedded and
> stored in pgvector. Evaluation results will be published here from milestone 4.

## Data sources

All public documents from Aalborg University. They are downloaded by
`scripts/download_docs.py` and not committed to this repository.

| Document | Language | Sections cited as |
|---|---|---|
| [Examination Policies and Procedures (2023)](https://www.aaudxp-cms.aau.dk/media/ay2frjck/en-eksamensordning-26-05-2023.pdf) | English | `8.1`, `3.5`, `Appendix 2` |
| [Joint rules for course and exam registration (2022)](https://www.aaudxp-cms.aau.dk/media/0gdahqod/joint-rules-for-course-and-exam-registration-at-aalborg-university-13-september-2022.pdf) | English | `Section 8` |
| [Studieordning, BSc Software, 2025, København](https://studieordninger.aau.dk/2025/50/5902) | Danish | `§ 12` |
| [Module descriptions, BSc Software, 2025](https://studieordninger.aau.dk/2025/50/5902/pdfcourses) | Danish | module code, e.g. `DSNSWCB133` |

## How ingestion works

1. **Parse** (`ingest/parse.py`): PDF text per page with pypdf, or the curriculum's HTML
   with BeautifulSoup. Running headers, page numbers and the table of contents are removed.
2. **Split into sections** (`ingest/chunk.py`): each document numbers its sections
   differently, so each source declares its heading style. Numbered headings are checked
   against the document's own table of contents, so numbered lists and footnotes are not
   mistaken for sections.
3. **Split into chunks** of at most 300 words with a 50-word overlap. Every chunk keeps its
   section number, title, page (PDF) or anchor (HTML), so answers can cite a deep link.
4. **Embed** (`ingest/embed.py`) with `intfloat/multilingual-e5-base`, a local multilingual
   model (Danish and English questions in the same vector space).
5. **Store** (`ingest/store.py`) in PostgreSQL + pgvector with an HNSW index for cosine
   similarity search. Re-running replaces a document's chunks, so there are no duplicates.

Staff names in the module descriptions ("Modulansvarlig") are dropped during ingestion.

## Tech stack

- **Backend:** Python 3.12, FastAPI, pydantic
- **Retrieval:** PostgreSQL 16 + pgvector (Docker Compose), local multilingual embeddings
  (`intfloat/multilingual-e5-base`)
- **LLM:** Claude API by default; switchable to a local model via Ollama in `.env`
- **Frontend:** React + TypeScript (Vite), from milestone 5

## Run it locally (Windows / PowerShell)

Requirements: Python 3.12, Docker Desktop (running), git.

```powershell
# 1. Configuration
Copy-Item .env.example .env        # then edit .env (password, API key)

# 2. Database
docker compose up -d               # starts Postgres 16 + pgvector

# 3. Python environment
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"

# 4. Documents: download, then parse + chunk + embed + store
python scripts/download_docs.py
python -m ingest --dry-run --show 5   # optional: inspect chunks without embedding
python -m ingest                      # first run downloads the embedding model (~1 GB)

# 5. Try retrieval (no LLM yet)
python scripts/search.py "Hvor mange eksamensforsøg har jeg?"

# 6. API
uvicorn api.main:app --reload      # http://localhost:8000/health and /docs
```

The database runs on port **5433** (not the default 5432) so it doesn't clash with a
locally installed PostgreSQL.

## Tests

```powershell
pytest                    # unit tests, no database needed
pytest -m integration     # real database + real documents (needs docker compose up and downloads)
ruff check .              # lint
```

## Project layout

| Path | Purpose |
|---|---|
| `api/` | FastAPI app (`/health` now, `/ask` in milestone 3) |
| `ingest/` | Parse, chunk, embed and store documents (`python -m ingest`) |
| `eval/` | Evaluation set and scoring script (milestone 4) |
| `scripts/download_docs.py` | Downloads the public source documents into `data/raw/` |
| `scripts/search.py` | Command-line retrieval test |
| `docker-compose.yml`, `docker/init.sql` | Postgres + pgvector |
| `tests/` | pytest tests |

## Roadmap

- [x] 1. Skeleton, Docker Compose with Postgres + pgvector, health endpoint
- [x] 2. Ingestion pipeline (chunking keeps section numbers)
- [ ] 3. `/ask` endpoint with citations and an "I don't know" path
- [ ] 4. Evaluation set (50 questions) + first results
- [ ] 5. React chat UI (Danish by default, EN/DA switch)
- [ ] 6. Better retrieval (hybrid search, re-ranking) with before/after numbers
- [ ] 7. CI, screenshots, architecture diagram

## License

MIT, see [LICENSE](LICENSE).

## Author

**Hamsa Hassan**, BSc Software Engineering student, Aalborg University Copenhagen

- GitHub: https://github.com/HamsaALT
- LinkedIn: https://www.linkedin.com/in/hamsa-hassan-85b3a3378/
