# ADR 0003 — SQLite + FTS5 + sqlite-vec with a brute-force fallback

## Context

The product must run fully offline on a laptop, keep a single data directory and
fetch nothing at runtime. Retrieval combines Spanish lexical search (BM25) with
dense vectors. A server database or a hosted vector store would add an
operational dependency that contradicts the local-first contract, while an
in-memory index would lose data on restart.

## Decision

Use SQLite as the only store:

- **Business data** through SQLAlchemy 2.x, WAL mode, `foreign_keys=ON` and
  Alembic migrations executed on startup.
- **Lexical search** in FTS5 with `unicode61 remove_diacritics 2`; the analyzer
  stores already-stemmed, accent-folded tokens in `chunks_fts`.
- **Vectors** in `sqlite-vec` `vec0` tables, one per embedding profile, with the
  clearance stored as an integer metadata column so the KNN SQL can filter.
- **Source of truth for vectors** is the `chunk_embeddings` table; `vec0` tables
  are derived indexes that can be rebuilt with `clinic-rag index rebuild`.
- **Fallback**: when the loadable extension or `enable_load_extension` is not
  available, a NumPy brute-force adapter implements the same cosine KNN and the
  same clearance filter. A parity test asserts identical top-5 results on a
  fixture corpus.

## Consequences

- One file directory, no daemon, no network, no credential, and a database the
  user can copy or inspect.
- FTS5 and `vec0` tables are not managed by Alembic. They are created at runtime
  by the adapters, while migration `0001` only creates FTS5; schema drift tests
  exclude these derived tables.
- The brute-force fallback is slower on large corpora, but the synthetic corpus
  (86 chunks in the seeded default) is far below the point where this matters.
- `sqlite-vec` must be shipped in the PyInstaller bundle; the frozen smoke test
  asserts that the extension loads on all three OSes.

## Alternatives considered

- **PostgreSQL + pgvector**: rejected; requires a server and credentials.
- **Chroma / Qdrant / LanceDB**: rejected; extra runtime dependency and a second
  storage format to back up.
- **Only NumPy brute force**: simpler, but loses the DB-native pre-filter and
  does not demonstrate a real vector index; kept as the fallback instead.
- **Only in-memory FTS index**: rejected; no persistence and no transactional
  consistency with chunks.
