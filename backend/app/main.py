from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text  # SQL string wrapper
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import auth, balances, expenses, groups, payments, users
from app.core.config import settings
from app.core.exceptions import AppError
from app.db.session import get_db

# Create ASGI application object
app = FastAPI(
    title="FairShare API",
    version="0.1.0",
    debug=settings.DEBUG,
)


@app.exception_handler(AppError)
def handle_app_error(request: Request, err: AppError):
    return JSONResponse(
        status_code=err.status_code,
        content={"detail": err.detail},
    )


@app.get("/health")
async def health(db: AsyncSession = Depends(get_db)) -> dict:
    """
    Health check endpoint
    Verifies the API is running and the database is reachable
    """
    await db.execute(text("SELECT 1"))  # Simple round trip check
    return {"status": "ok", "db": "connected", "env": settings.APP_ENV}


app.include_router(auth.router)
app.include_router(groups.router)
app.include_router(users.router)
app.include_router(expenses.router)
app.include_router(balances.router)
app.include_router(payments.router)
