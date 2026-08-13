import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.group import Group, GroupMember
from app.models.user import User


async def _make_user(db_session, username="admin", email="admin@example.com") -> User:
    user = User(
        id=uuid.uuid7(),
        username=username,
        email=email,
        hashed_password="dummy-hash",
    )
    db_session.add(user)
    await db_session.flush()
    return user


async def test_group_model_fields(db_session):
    admin = await _make_user(db_session)

    group = Group(name="Trip to Hell", admin_id=admin.id)
    db_session.add(group)
    await db_session.flush()

    assert group.id is not None
    assert group.name == "Trip to Hell"
    assert group.admin_id == admin.id
    assert group.invite_token is not None
    assert group.created_at is not None


async def test_group_invite_token_is_unique_per_group(db_session):
    admin = await _make_user(db_session)

    g1 = Group(name="Group 1", admin_id=admin.id)
    g2 = Group(name="Group 2", admin_id=admin.id)
    db_session.add_all([g1, g2])
    await db_session.flush()

    assert g1.invite_token != g2.invite_token


async def test_group_member_model_fields(db_session):
    admin = await _make_user(db_session)
    group = Group(name="Trip to Hell", admin_id=admin.id)
    db_session.add(group)
    await db_session.flush()

    member = GroupMember(group_id=group.id, user_id=admin.id)
    db_session.add(member)
    await db_session.flush()

    assert member.group_id == group.id
    assert member.user_id == admin.id
    assert member.joined_at is not None


async def test_group_member_composite_pk_prevents_duplicate(db_session):
    admin = await _make_user(db_session)
    group = Group(name="Trip to Hell", admin_id=admin.id)
    db_session.add(group)
    await db_session.flush()

    db_session.add(GroupMember(group_id=group.id, user_id=admin.id))
    await db_session.flush()

    # Same (group_id, user_id) pair again - should violate composite PK
    db_session.add(GroupMember(group_id=group.id, user_id=admin.id))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_group_relationship_loads_member(db_session):
    admin = await _make_user(db_session)
    other = await _make_user(db_session, username="friend", email="friend@example.com")

    group = Group(name="Trip to Hell", admin_id=admin.id)
    db_session.add(group)
    await db_session.flush()

    db_session.add_all(
        [
            GroupMember(group_id=group.id, user_id=admin.id),
            GroupMember(group_id=group.id, user_id=other.id),
        ]
    )
    await db_session.flush()
    await db_session.refresh(group, attribute_names=["members"])

    assert len(group.members) == 2
    member_user_ids = {m.user_id for m in group.members}
    assert member_user_ids == {admin.id, other.id}
