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
  B["main.py\nFastAPI app - mounts routers"]
  C["schemas/\nPydantic - validates request body and shapes response"]
  D["api/\nRoute handlers - orchestrate logic, call dependencies"]
  E["core/\nBusiness logic - JWT, hashing, debt algorithm"]
  F["models/ + db/\nSQLAlchemy ORM + async session"]
  G["PostgreSQL"]

  A --> B --> C --> D --> E --> F --> G
```

| Layer | Location | Responsibility |
|---|---|---|
| Entrypoint | `app/main.py` | Creates the FastAPI app, mounts routers, registers startup events |
| Schemas | `app/schemas/` | Pydantic models - validate incoming data, shape outgoing JSON |
| Routes | `app/api/` | HTTP handlers - one file per domain (auth, users, groups, expenses) |
| Core | `app/core/` | Stateless logic - security (JWT, argon2), settings, shared dependencies |
| Data | `app/models/` + `app/db/` | SQLAlchemy ORM models, async engine, session factory, Alembic migrations |

## Current API surface

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | No | Health check |
| `POST` | `/aut/register` | No | Register account |
| `POST` | `/auth/login` | No | Login, returns JWT |
| `GET` | `/users/me` | Yes | Current user profile |
| `POST` | `/groups` | Yes | Create group |
| `GET` | `/groups` | Yes | List own groups |
| `GET` | `/groups/{id}` | Yes | Group detail + members |
| `POST` | `/groups/join/{token}` | Yes | Join via invite link |
| `DELETE` | `/groups/{id}` | Delete group (admin only) |

## Key design decisions

- **Fully async**: `asyncpg` driver, `async_sessionmaker`, no sync SQLAlchemy anywhere.
  - Avoids subtle bugs from mixing sync and async code in a single FastAPI app.
- **Schemas ≠ models**: Pydantic schemas and SQLAlchemy models are kept strictly separate.
  - The DB shape and the API shape evolve independently; passwords never leak into responses.
- **`get_db` as dependency**: every route that needs the DB declares `db: AsyncSession = Depends(get_db)`.
  - The session commits on success, rolls back on any exception, and is never shared across requests.
- **`get_current_user` as dependency**: any route that requires auth simply declares `user: User = Depends(get_current_user)`.
  - Auth logic lives in one place.
- **Explicit FK cascade strategy**:
  - `ON DELETE RESTRICT` on `groups.admin_id` prevents silent data loss when an admin deletes their account.
  - `ON DELETE CASCADE` on `group_members` cleans up memberships automatically.
  - Business-rule checks (open debts, ownership transfer) are enforced at the application layer before the DB constraint is reached.

See [docs/adr/](adr/).


## Frontend layers

> Frontend scaffolding is not yet implemented. This section will be updated

## Infrastructure

> Infrastructure scaffolding is not yet implemented. This section will be updated
