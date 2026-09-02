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
| Services | `app/services/` | Business logic + all DB queries - one module per domain (auth, groups, expenses). Raises domain exceptions on failure |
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
| `DELETE` | `/groups/{id}` | Yes | Delete group (admin only, blocked if group has expenses - see below) |
| `POST` | `/expenses` | Yes | Create expense (equal/exact/percentage split, multiple payers) |
| `GET` | `/expenses/group/{group_id}` | Yes | List expenses for a group |

## Key design decisions

- **Fully async SQLAlchemy** — see [ADR-003](adr/003_async-sqlalchemy.md).
- **Schemas ≠ models**: Pydantic schemas and SQLAlchemy models are kept strictly separate.
  - The DB shape and the API shape evolve independently; passwords never leak into responses.
- **Service layer separates routes from business logic and DB queries** — see [ADR-007](adr/007_service-layer.md).
- **Domain exceptions over `HTTPException`** — see [ADR-008](adr/008_domain-exceptions.md).
- **`get_db` as dependency**: every route that needs the DB declares `db: AsyncSession = Depends(get_db)`.
  - The session commits on success, rolls back on any exception, and is never shared across requests.
- **`get_current_user` as dependency**: any route that requires auth simply declares `user: User = Depends(get_current_user)`.
  - Auth logic — token decoding, UUID validation, active-user check — lives in one place and delegates the actual DB lookup to `user_service.get_by_id`.
- **Money as integer cents; multi-payer, multi-split-type expenses** — see [ADR-009](adr/009_money-as-cents-multi-payer-splits.md).
- **Percentage splits use the largest remainder method, not size-based rounding** — leftover cents go to the largest rounding remainder, not the largest share. See [data-model.md](data-model.md#splitting-logic) for the worked example.
- **Explicit FK cascade strategy**:
  - `ON DELETE RESTRICT` on `groups.admin_id` — see [ADR-005](adr/005_restrict-admin-fk.md).
  - `ON DELETE CASCADE` on `group_members` cleans up memberships automatically.
  - `expenses.group_id`, `expenses.created_by`, and the `user_id` FKs on `expense_payers`/`expense_shares` have no `ON DELETE` clause, so Postgres defaults to blocking the delete (`NO ACTION`) whenever a related expense row exists. This is deliberate, not an oversight: financial records should never silently disappear via a cascade.
  - Business-rule checks (open debts, ownership transfer) are enforced at the application layer before the DB constraint is reached.
- **Explicit flush to translate FK violations into domain exceptions** *(planned — see note below)*: when a service performs a delete that could hit a DB-level `RESTRICT`/`NO ACTION` constraint (e.g. `group_service.delete`), it should call `await db.flush()` immediately after `db.delete(...)` and catch `IntegrityError` there, rather than letting the constraint violation surface later at commit time in `get_db()`. This keeps the API layer returning clean domain errors (`409 GroupHasExpensesError`) instead of a raw 500.
  - **Status**: designed but not yet confirmed applied to `group_service.py`, and not covered by a test. Treat this section as the intended behavior until verified.
  - **Interim scope** (once applied): deleting a group is blocked whenever *any* expense record exists for it, not only when there's an unsettled balance. This is intentionally conservative until the debt/balance calculation service (planned for a later slice) exists — at that point, this check will be tightened to only block on a non-zero balance.

See [docs/adr/](adr/).


## Frontend layers

> Frontend scaffolding is not yet implemented. This section will be updated

## Infrastructure

> Infrastructure scaffolding is not yet implemented. This section will be updated
