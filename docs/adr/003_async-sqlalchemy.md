# ADR-003: Fully async SQLAlchemy

**Date:** May 2026

## Context

FastAPI is async-native. The DB driver choice determines whether request handlers can yield
control during I/O or block the event loop. With a shared expense app, most endpoints are
DB-bound — the driver choice directly impacts concurrency.

## Decision

Use `asyncpg` as the PostgreSQL driver with SQLAlchemy's async engine (`create_async_engine`)
and async session factory (`async_sessionmaker`). No sync SQLAlchemy anywhere in the codebase.
 
## Alternatives considered

- **Sync SQLAlchemy + `psycopg2`**: simpler, better documented, but blocks the event loop on
  every DB call — defeats the purpose of async FastAPI under concurrent load.
- **Sync SQLAlchemy in a thread pool** (`run_in_executor`): avoids blocking but adds overhead
  and complexity with no real benefit over going fully async.
- **Mixed sync/async**: the most common footgun — async routes accidentally calling sync DB
  code causes subtle deadlocks and `MissingGreenlet` errors that are hard to debug.

## Consequences

- All DB calls must be awaited — no accidental sync calls slip through.
- Alembic requires a separate async runner in `env.py` (handled via `asyncio.run`).
- Slightly steeper learning curve.
- Tests require `anyio` and an async-capable test client (`httpx.AsyncClient`).
