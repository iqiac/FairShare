# ADR-008: Self-contained domain exceptions over HTTPException in services

**Date:** August 2026

## Context

With business logic moved into `app/services/` (ADR-007), an error like "group not
found" or "email already registered" needs to become an HTTP response with a specific
status code. The question is which layer decides the status code, and how that
decision reaches `main.py`.

## Decision

Domain exceptions live in `app/core/exceptions.py` and inherit from a base `AppError`,
which carries its own `status_code` and `detail`:

```python
class AppError(Exception):
    status_code: int = 500
    detail: str = "Internal server error"

class GroupNotFoundError(AppError):
    status_code = 404
    detail = "Group not found"
```

Services raise these directly (`raise GroupNotFoundError()`) — no HTTP imports needed.
A single handler in `main.py`, registered once for the `AppError` base class, converts
any subclass into the matching `JSONResponse`:

```python
@app.exception_handler(AppError)
def handle_app_error(request: Request, err: AppError):
    return JSONResponse(status_code=err.status_code, content={"detail": err.detail})
```

## Alternatives considered

- **`HTTPException` raised directly in services**: simplest option, no extra files.
  Rejected because it couples the service layer to FastAPI — services could not be
  reused outside an HTTP context (e.g. a future CLI or background job), and unit
  testing a service means asserting on a framework-specific exception type.
- **One `@app.exception_handler` per exception type**: keeps exceptions themselves
  free of any HTTP concept (no `status_code` attribute), fully separating "what went
  wrong" from "what HTTP status that becomes". Rejected because it requires touching
  two files for every new error case (`exceptions.py` and `main.py`), and `main.py`
  grows one handler per exception indefinitely — unwieldy past ~10 exception types.

## Consequences

- Adding a new domain error is a single class in `exceptions.py`; `main.py` never changes.
- Exceptions carry a small amount of HTTP knowledge (a status code), which is a
  deliberate compromise — acceptable since this project has and will only ever have
  one transport (REST over HTTP).
- Services remain free of `fastapi` imports, so they can be unit tested by asserting
  on the exception type alone, independent of any HTTP response.
