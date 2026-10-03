# ADR-005: Service layer between API routes and models

**Date:** Aug 2026

## Context

Early routes (`api/auth.py`, `api/groups.py`) contained SQLAlchemy queries directly
inside route handlers, alongside request parsing and response shaping. As the number
of routes grew, this mixed two concerns in one file: HTTP handling and business logic,
including DB queries and domain rules like "reject duplicate emails" or "only the
admin can delete a group".

## Decision

Introduce `app/services/`, one module per domain (`user_service.py`, `group_service.py`).
All SQLAlchemy queries and business rules live there. `app/api/` route handlers only:

- parse and validate the request via a Pydantic schema (validation itself stays in `schemas/`)
- call one or more service functions
- return the result, letting FastAPI serialize it via `response_model`

Route handlers never build queries. They receive an AsyncSession from get_db and pass it to services, but never call select() or use the session themselves.

## Alternatives considered

- **Repository pattern** (`api/ → services/ → repositories/ → db`): isolates the ORM
  behind an interface, allowing SQLAlchemy to be swapped later. Rejected as
  over-engineering for a project of this size — there's no realistic scenario where
  the ORM gets replaced, and the extra layer adds indirection without payoff.
- **Queries inline in routes** (original approach): simplest to write initially, but
  routes become untestable without spinning up FastAPI, and business rules end up
  duplicated or scattered across handlers as the API surface grows.

## Consequences

- Route handlers are short and read as a sequence of steps: parse → call service → return.
- Services are plain functions taking typed arguments, plus an AsyncSession when they touch the database — testable directly, without HTTP or FastAPI in the loop.
- Every new domain (expenses, balances) follows the same shape: a service module first,
  a thin route file second.
- One additional file per domain compared to the inline approach — acceptable tradeoff.
