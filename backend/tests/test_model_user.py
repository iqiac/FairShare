import uuid

from app.models.group import Group, GroupMember  # noqa: F401 - needed for mapper config
from app.models.user import User


async def test_user_model_fields(db_session):
    username = "someName"
    email = "test@example.com"
    hash = "dummy-hash"

    user = User(
        id=uuid.uuid7(),
        username=username,
        email=email,
        hashed_password=hash,
    )
    db_session.add(user)
    await db_session.flush()  # Write to DB without committing

    assert user.id is not None
    assert user.username == username
    assert user.email == email
    assert user.is_active is True  # Default applied
    assert user.created_at is not None  # Server default applied
