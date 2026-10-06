from httpx import AsyncClient

# --------------------------------------------------------------------------------------
# Auth
# --------------------------------------------------------------------------------------

PASSWORD = "password"


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


async def register(
    client: AsyncClient,
    username: str,
    email: str | None = None,
    password: str = PASSWORD,
):
    response = await client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email if email is not None else f"{username}@example.com",
            "password": password,
        },
    )
    assert response.status_code == 201, response.json()
    return response.json()


async def login(client: AsyncClient, identifier: str, password: str = PASSWORD):
    response = await client.post(
        "/auth/login",
        json={"identifier": identifier, "password": password},
    )
    assert response.status_code == 200, response.json()
    return response.json()


async def make_authed_user(
    client: AsyncClient,
    username: str,
    email: str | None = None,
    password: str = PASSWORD,
) -> dict:
    """Register and log in a user over HTTP. Returns {"id", "token"}"""
    user = await register(client, username, email, password)
    tokens = await login(client, username, password)
    return {"id": user["id"], "token": tokens["access_token"]}


# --------------------------------------------------------------------------------------
# Groups
# --------------------------------------------------------------------------------------


async def create_group(client: AsyncClient, token: str, name: str) -> dict:
    response = await client.post(
        "/groups",
        json={"name": name},
        headers=auth_header(token),
    )
    assert response.status_code == 201, response.json()
    return response.json()


async def join_group(client: AsyncClient, token: str, invite_token: str) -> dict:
    response = await client.post(
        f"/groups/join/{invite_token}",
        headers=auth_header(token),
    )
    assert response.status_code == 201, response.json()
    return response.json()


async def setup_group_with_members(
    client: AsyncClient, size: int = 2
) -> tuple[list[dict], str]:
    """Group with `size` logged-in members; the first is admin.
    Returns (members, group_id), each member being {"id", "token"}."""
    usernames = [f"user{i}" for i in range(size)]
    members = [await make_authed_user(client, name) for name in usernames]

    group = await create_group(client, members[0]["token"], "Test group")
    for member in members[1:]:
        await join_group(client, member["token"], group["invite_token"])

    return members, group["id"]


# --------------------------------------------------------------------------------------
# Expenses
# --------------------------------------------------------------------------------------


def expense_payload(
    amount: int,
    payers: list[tuple[str, int]],
    participant_ids: list[str] | None = None,
    raw_shares: list[tuple[str, int]] | None = None,
    split_type: str = "equal",
    currency: str = "CHF",
    description: str = "Expense",
) -> dict:
    """Build a POST /expenses body. Separate from create_expense so
    tests can post invalid payloads and assert on the error response"""
    payload = {
        "description": description,
        "amount": amount,
        "currency": currency,
        "split_type": split_type,
        "payers": [
            {"user_id": user_id, "amount_paid": paid} for user_id, paid in payers
        ],
    }
    if participant_ids is not None:
        payload["participant_ids"] = participant_ids
    if raw_shares is not None:
        payload["shares"] = [
            {"user_id": user_id, "value": value} for user_id, value in raw_shares
        ]
    return payload


async def create_expense(
    client: AsyncClient,
    token: str,
    group_id: str,
    amount: int,
    payers: list[tuple[str, int]],
    participant_ids: list[str] | None = None,
    raw_shares: list[tuple[str, int]] | None = None,
    split_type: str = "equal",
    currency: str = "CHF",
    description: str = "Expense",
) -> dict:
    response = await client.post(
        f"/groups/{group_id}/expenses",
        json=expense_payload(
            amount,
            payers,
            participant_ids=participant_ids,
            raw_shares=raw_shares,
            split_type=split_type,
            currency=currency,
            description=description,
        ),
        headers=auth_header(token),
    )

    assert response.status_code == 201, response.json()
    return response.json()


# --------------------------------------------------------------------------------------
# Expenses
# --------------------------------------------------------------------------------------


async def create_payment(
    client: AsyncClient,
    token: str,
    group_id: str,
    from_user: str,
    to_user: str,
    amount: int,
    currency: str = "CHF",
) -> dict:
    response = await client.post(
        f"/groups/{group_id}/payments",
        json={
            "from_user": from_user,
            "to_user": to_user,
            "amount": amount,
            "currency": currency,
        },
        headers=auth_header(token),
    )
    assert response.status_code == 201, response.json()
    return response.json()
