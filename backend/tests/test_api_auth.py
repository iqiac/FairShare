import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from helpers_api import PASSWORD, auth_header, login, register
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import ALGORITHM
from app.models.user import User

USERNAME = "Username"
EMAIL = "name@domain.com"


def forge_token(sub: str, expires_in: timedelta = timedelta(hours=1)) -> str:
    """Correctly signed token with arbitrary claims - the only way to reach the
    code behind signature verification."""
    return jwt.encode(
        {"sub": sub, "exp": datetime.now(UTC) + expires_in},
        settings.SECRET_KEY,
        algorithm=ALGORITHM,
    )


# --------------------------------------------------------------------------------------
# Registration
# --------------------------------------------------------------------------------------


async def test_register_success(client: AsyncClient):
    response = await client.post(
        "/auth/register",
        json={"username": USERNAME, "email": EMAIL, "password": PASSWORD},
    )

    assert response.status_code == 201
    data = response.json()
    assert data["username"] == USERNAME
    assert data["email"] == EMAIL
    assert data["is_active"] is True
    assert "id" in data
    assert "hashed_password" not in data


async def test_register_duplicate_username(client: AsyncClient):
    await register(client, USERNAME, EMAIL)

    response = await client.post(
        "/auth/register",
        json={
            "username": USERNAME,
            "email": "different@email.com",
            "password": PASSWORD,
        },
    )

    assert response.status_code == 400
    assert "already taken" in response.json()["detail"]


async def test_register_duplicate_email(client: AsyncClient):
    await register(client, USERNAME, EMAIL)

    response = await client.post(
        "/auth/register",
        json={"username": "differentName", "email": EMAIL, "password": PASSWORD},
    )

    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "name", "email": "not-an-email", "password": "password"},
        {"username": "name", "email": "valid@example.com"},  # missing password
        {"username": "name", "password": "password"},  # missing email
        {"email": "valid@example.com", "password": "password"},  # missing username
        {},  # missing all
    ],
    ids=["invalid_email", "no_password", "no_email", "no_username", "empty"],
)
async def test_register_invalid_payload(client: AsyncClient, payload):
    response = await client.post("/auth/register", json=payload)

    assert response.status_code == 422


# --------------------------------------------------------------------------------------
# Login
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize("identifier", [USERNAME, EMAIL], ids=["username", "email"])
async def test_login_success(client: AsyncClient, identifier):
    await register(client, USERNAME, EMAIL)

    response = await client.post(
        "/auth/login", json={"identifier": identifier, "password": PASSWORD}
    )

    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer"
    assert len(data["access_token"]) > 20  # Sanity check it's a real JWT


async def test_login_wrong_password(client: AsyncClient):
    await register(client, USERNAME, EMAIL)

    response = await client.post(
        "/auth/login", json={"identifier": USERNAME, "password": "wrongpassword"}
    )

    assert response.status_code == 401


async def test_login_nonexistent_user(client: AsyncClient):
    response = await client.post(
        "/auth/login", json={"identifier": EMAIL, "password": PASSWORD}
    )

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# /users/me
# --------------------------------------------------------------------------------------


async def test_me_success(client: AsyncClient):
    await register(client, USERNAME, EMAIL)
    token = (await login(client, EMAIL))["access_token"]

    response = await client.get("/users/me", headers=auth_header(token))

    assert response.status_code == 200
    data = response.json()
    assert data["username"] == USERNAME
    assert data["email"] == EMAIL
    assert data["is_active"] is True
    assert "hashed_password" not in data


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalidToken"},
        {"Authorization": "NotBearer sometoken"},
    ],
    ids=["no_header", "garbage_token", "wrong_scheme"],
)
async def test_me_rejects_malformed_auth(client: AsyncClient, headers):
    response = await client.get("/users/me", headers=headers)

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# Correctly signed tokens that must still be rejected
# --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "build_token",
    [
        lambda user_id: forge_token("not-a-uuid"),
        lambda user_id: forge_token(str(uuid.uuid7())),
        lambda user_id: forge_token(user_id, expires_in=timedelta(minutes=-1)),
    ],
    ids=["non_uuid_sub", "unknown_user", "expired"],
)
async def test_me_rejects_signed_but_invalid_tokens(client: AsyncClient, build_token):
    user = await register(client, USERNAME, EMAIL)

    response = await client.get(
        "/users/me", headers=auth_header(build_token(user["id"]))
    )

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# Deactivated accounts
# --------------------------------------------------------------------------------------


async def test_inactive_user_loses_access(
    client: AsyncClient, db_session: AsyncSession
):
    """Deactivation must revoke access immediately, including tokens issued
    before it - not just block future logins."""
    user = await register(client, USERNAME, EMAIL)
    token = (await login(client, USERNAME))["access_token"]

    db_user = await db_session.get(User, uuid.UUID(user["id"]))
    assert db_user is not None
    db_user.is_active = False
    await db_session.flush()

    me = await client.get("/users/me", headers=auth_header(token))
    relogin = await client.post(
        "/auth/login", json={"identifier": USERNAME, "password": PASSWORD}
    )

    assert me.status_code == 401
    assert relogin.status_code == 401


# --------------------------------------------------------------------------------------
# Cookie sessions (browser / PWA)
# --------------------------------------------------------------------------------------


async def start_session(client: AsyncClient, identifier: str = USERNAME):
    return await client.post(
        "/auth/session", json={"identifier": identifier, "password": PASSWORD}
    )


async def test_session_sets_hardened_cookie(client: AsyncClient):
    await register(client, USERNAME, EMAIL)

    response = await start_session(client)

    assert response.status_code == 200
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("fairshare_session=")
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=strict" in cookie
    assert "max-age=" in cookie


async def test_session_body_has_user_but_no_token(client: AsyncClient):
    """Page scripts must never see the token."""
    await register(client, USERNAME, EMAIL)

    data = (await start_session(client)).json()

    assert data["username"] == USERNAME
    assert "access_token" not in data


async def test_cookie_authenticates_requests(client: AsyncClient):
    await register(client, USERNAME, EMAIL)
    await start_session(client)  # httpx keeps the cookie, like a browser

    response = await client.get("/users/me")

    assert response.status_code == 200
    assert response.json()["username"] == USERNAME


async def test_session_wrong_password_sets_no_cookie(client: AsyncClient):
    await register(client, USERNAME, EMAIL)

    response = await client.post(
        "/auth/session", json={"identifier": USERNAME, "password": "wrong"}
    )

    assert response.status_code == 401
    assert "set-cookie" not in response.headers


async def test_logout_clears_the_cookie(client: AsyncClient):
    await register(client, USERNAME, EMAIL)
    await start_session(client)

    logout = await client.post("/auth/logout")
    me = await client.get("/users/me")

    assert logout.status_code == 204
    assert me.status_code == 401


async def test_bearer_header_takes_precedence_over_cookie(client: AsyncClient):
    """An invalid bearer token is rejected even when a valid cookie is present:
    the precedence is deterministic, not a fallback."""
    await register(client, USERNAME, EMAIL)
    await start_session(client)

    response = await client.get("/users/me", headers=auth_header("invalidToken"))

    assert response.status_code == 401


async def test_inactive_user_loses_cookie_session(
    client: AsyncClient, db_session: AsyncSession
):
    user = await register(client, USERNAME, EMAIL)
    await start_session(client)

    db_user = await db_session.get(User, uuid.UUID(user["id"]))
    assert db_user is not None
    db_user.is_active = False
    await db_session.flush()

    response = await client.get("/users/me")

    assert response.status_code == 401
