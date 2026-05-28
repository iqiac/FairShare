import pytest
from helpers import login, register
from httpx import AsyncClient


@pytest.fixture
def username() -> str:
    return "Username"


@pytest.fixture
def email() -> str:
    return "name@domain.com"


@pytest.fixture
def password() -> str:
    return "password"


# --------------------------------------------------------------------------------------
# Registration
# --------------------------------------------------------------------------------------


async def test_register_success(client: AsyncClient, username, email, password):
    response = await client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email,
            "password": password,
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["username"] == username
    assert data["email"] == email
    assert data["is_active"] is True
    assert "id" in data
    assert "hashed_password" not in data


async def test_register_duplicate_username(
    client: AsyncClient, username, email, password
):
    payload = {"username": username, "email": email, "password": password}

    await client.post("/auth/register", json=payload)
    payload["email"] = "different@email.com"
    response = await client.post("/auth/register", json=payload)

    assert response.status_code == 400
    assert "already taken" in response.json()["detail"]


async def test_register_duplicate_email(client: AsyncClient, username, email, password):
    payload = {"username": username, "email": email, "password": password}

    await client.post("/auth/register", json=payload)
    payload["username"] = "differentName"
    response = await client.post("/auth/register", json=payload)

    assert response.status_code == 400
    assert "already registered" in response.json()["detail"]


@pytest.mark.parametrize(
    "payload",
    [
        {
            "username": "name",
            "email": "not-an-email",
            "password": "password",
        },  # invalid email format
        {"username": "name", "email": "valid@example.com"},  # missing password
        {"username": "name", "password": "password"},  # missing email
        {"email": "valid@example.com", "password": "password"},  # missing username
        {"password": "password"},  # missing username and email
        {"email": "valid@example.com"},  # missing username and password
        {"username": "name"},  # missing email and password
        {},  # missing all
    ],
)
async def test_register_invalid_payload(client: AsyncClient, payload):
    response = await client.post("/auth/register", json=payload)
    assert response.status_code == 422


# --------------------------------------------------------------------------------------
# Login
# --------------------------------------------------------------------------------------


async def test_login_username_success(client: AsyncClient, username, email, password):
    await register(client, username, email, password)

    response = await client.post(
        "/auth/login",
        json={
            "identifier": username,
            "password": password,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert len(data["access_token"]) > 20  # Sanity check it's a real JWT


async def test_login_email_success(client: AsyncClient, username, email, password):
    await register(client, username, email, password)

    response = await client.post(
        "/auth/login",
        json={
            "identifier": email,
            "password": password,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert len(data["access_token"]) > 20  # Sanity check it's a real JWT


async def test_login_wrong_password(client: AsyncClient, username, email, password):
    await register(client, username, email, password)

    response = await client.post(
        "/auth/login",
        json={
            "identifier": username,
            "password": "wrongpassword",
        },
    )

    assert response.status_code == 401


async def test_login_nonexistent_user(client: AsyncClient, email, password):
    # No registration

    response = await client.post(
        "/auth/login",
        json={
            "identifier": email,
            "password": password,
        },
    )

    assert response.status_code == 401


# --------------------------------------------------------------------------------------
# /users/me (protected route)
# --------------------------------------------------------------------------------------


async def test_me_success(client: AsyncClient, username, email, password):
    await register(client, username, email, password)
    token = (await login(client, email, password))["access_token"]

    response = await client.get(
        "/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert response.status_code == 200
    data = response.json()
    assert data["username"] == username
    assert data["email"] == email
    assert data["is_active"] is True


async def test_me_no_token(client: AsyncClient):
    response = await client.get("/users/me")

    assert response.status_code == 401


async def test_me_invalid_token(client: AsyncClient):
    response = await client.get(
        "/users/me",
        headers={"Authorization": "Bearer invalidToken"},
    )

    assert response.status_code == 401


async def test_me_malformed_bearer(client: AsyncClient):
    response = await client.get(
        "/users/me",
        headers={"Authorization": "NotBearer sometoken"},
    )

    assert response.status_code == 401
