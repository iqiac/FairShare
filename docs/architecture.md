# Architecture

## System overview

FairShare is a monorepo containing a FastAPI backend, a React frontend, and infrastructure configuration.

```mermaid
graph TD
  Client["Browser / Mobile"]
  Caddy["Caddy (reverse proxy + TLS)"]
  Frontend["Frontend container\nReact + nginx"]
  Backend["Backend container\nFastAPI"]
  DB["PostgreSQL container"]

  Client --> Caddy
  Caddy -->|"/api/*"| Backend
  Caddy -->|"/*"| Frontend
  Backend --> DB
```

## Backend layers

Requests flow through five distinct layers, each with a single responsibility:

```mermaid
flowchart TD
  A["HTTP request"]
  B["main.py\nFastAPI app - mounts routers, exception handlers"]
  C["api/\nRoute handlers - parse request, call service, return response"]
  D["schemas/\nPydantic - validates request body and shapes response"]
  E["services/\nBusiness logic + all DB queries - touches SQLAlchemy queries"]
  F["core/\nStateless utilities - JWT, hashing, debt algorithm"]
  G["models/ + db/\nSQLAlchemy ORM + async session"]
  H["PostgreSQL"]

  A --> B --> C
  C --> D
  C --> E
  E --> F
  E --> G --> H
```

| Layer | Location | Responsibility |
|---|---|---|
| Entrypoint | `app/main.py` | Creates the FastAPI app, mounts routers, registers exception handlers |
| Schemas | `app/schemas/` | Pydantic models - validate incoming data, shape outgoing JSON |
| Routes | `app/api/` | HTTP handlers - parse request, call a service, return the result. No DB queries, no business logic |
| Services | `app/services/` | Business logic + all DB queries - one module per domain (auth, groups). Raises domain exceptions on failure |
| Core | `app/core/` | Stateless logic - security (JWT, argon2), settings, shared dependencies (`get_current_user`), domain exceptions |
| Data | `app/models/` + `app/db/` | SQLAlchemy ORM models, async engine, session factory, Alembic migrations |

## Current API surface

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | No | Health check |
| `POST` | `/auth/register` | No | Register account |
| `POST` | `/auth/login` | No | Login, returns JWT |
| `GET` | `/users/me` | Yes | Current user profile |
| `POST` | `/groups` | Yes | Create group |
| `GET` | `/groups` | Yes | List own groups |
| `GET` | `/groups/{id}` | Yes | Group detail + members |
| `POST` | `/groups/join/{token}` | Yes | Join via invite link |
| `POST` | `/groups/{group_id}/invite/regenerate` | Yes | Regenerate invite link |
| `DELETE` | `/groups/{id}` | Yes | Delete group (admin only) |

## Key design decisions

- **Fully async**: `asyncpg` driver, `async_sessionmaker`, no sync SQLAlchemy anywhere.
  - Avoids subtle bugs from mixing sync and async code in a single FastAPI app.
- **Schemas ≠ models**: Pydantic schemas and SQLAlchemy models are kept strictly separate.
  - The DB shape and the API shape evolve independently; passwords never leak into responses.
- **`api/` ≠ `services/`**: routes never touch SQLAlchemy directly; all queries and business rules live in `app/services/`.
  - Routes stay a thin HTTP layer: parse input, call one service function, return the result.
  - Services have no FastAPI or HTTP imports, so they're reusable outside a request context and testable without spinning up the app.
- **Domain exceptions over `HTTPException`**: services raise typed exceptions (`GroupNotFoundError`, `InvalidCredentialsError`, etc.) that subclass `AppError` and carry their own `status_code` and `detail`.
  - A single `@app.exception_handler(AppError)` in `main.py` maps every domain exception to its HTTP response — adding a new exception type never requires touching `main.py`.
  - Keeps the api layer free of `raise HTTPException(...)` calls scattered across route handlers.
- **`get_db` as dependency**: every route that needs the DB declares `db: AsyncSession = Depends(get_db)`.
  - The session commits on success, rolls back on any exception, and is never shared across requests.
- **`get_current_user` as dependency**: any route that requires auth simply declares `user: User = Depends(get_current_user)`.
  - Auth logic — token decoding, UUID validation, active-user check — lives in one place and delegates the actual DB lookup to `user_service.get_by_id`.
- **Explicit FK cascade strategy**:
  - `ON DELETE RESTRICT` on `groups.admin_id` prevents silent data loss when an admin deletes their account.
  - `ON DELETE CASCADE` on `group_members` cleans up memberships automatically.
  - Business-rule checks (open debts, ownership transfer) are enforced at the application layer before the DB constraint is reached.

See [docs/adr/](adr/).


## Frontend layers

> Frontend scaffolding is not yet implemented. This section will be updated

## Infrastructure

> Infrastructure scaffolding is not yet implemented. This section will be updated
