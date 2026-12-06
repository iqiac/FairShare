import os

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.session import Base, get_db
from app.main import app

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "sqlite+aiosqlite:///:memory:",  # Local default: in-memory SQLite
)

IS_SQLITE = TEST_DATABASE_URL.startswith("sqlite")

# scope="session": created once for entire test run, shared across all tests
# scope="function": default, created fresh for each test function and torn down after


@pytest.fixture(scope="session")
def anyio_backend():  # Tells pytest-anyio which async backend to use
    return "asyncio"


@pytest.fixture(scope="session")
async def engine():
    kwargs = {}
    if IS_SQLITE:
        kwargs["connect_args"] = {"check_same_thread": False}  # Disable for async
        kwargs["poolclass"] = StaticPool  # Connections share single in-memory SQLite DB
    engine = create_async_engine(url=TEST_DATABASE_URL, **kwargs)

    if IS_SQLITE:
        # SQLite ignores foreign keys unless asked per connection, so cascades and FK
        # constraints would silently do nothing here while working on Postgres in CI
        @event.listens_for(engine.sync_engine, "connect")
        def _enable_foreign_keys(dbapi_conn, _):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    # Postgres: schema comes from Alembic, so drift fails loudly
    yield engine
    await engine.dispose()  # Close all connections


@pytest.fixture
async def db_session(engine):
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
        await session.rollback()  # Discard any row modifications done in tests


@pytest.fixture
async def client(db_session: AsyncSession):
    """AsyncClient with DB dependency overridden to use test session."""

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="https://test/api"
    ) as c:
        yield c
    app.dependency_overrides.clear()  # Remove overrides
