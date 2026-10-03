import uuid

import pytest
from helpers_db import build_group, build_user
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models.group import Group, GroupMember


async def test_foreign_keys_are_enforced(db_session):
    db_session.add(GroupMember(group_id=uuid.uuid7(), user_id=uuid.uuid7()))
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_group_model_fields(db_session):
    admin = await build_user(db_session)

    group = Group(name="Trip to Hell", admin_id=admin.id)
    db_session.add(group)
    await db_session.flush()

    assert group.id is not None
    assert group.name == "Trip to Hell"
    assert group.admin_id == admin.id
    assert group.invite_token is not None
    assert group.created_at is not None


async def test_group_invite_token_is_unique_per_group(db_session):
    admin = await build_user(db_session, "admin")

    g1 = Group(name="Group 1", admin_id=admin.id)
    g2 = Group(name="Group 2", admin_id=admin.id)
    db_session.add_all([g1, g2])
    await db_session.flush()

    assert g1.invite_token != g2.invite_token


async def test_group_member_model_fields(db_session):
    admin = await build_user(db_session, "admin")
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
    admin = await build_user(db_session, "admin")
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
    admin = await build_user(db_session, "admin")
    other = await build_user(db_session, "friend")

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


async def test_deleting_group_deletes_its_members(db_session):
    admin = await build_user(db_session, "admin")
    other = await build_user(db_session, "friend")
    group = await build_group(db_session, admin, extra_members=[other])
    group_id = group.id

    await db_session.delete(group)
    await db_session.flush()

    remaining = await db_session.scalars(
        select(GroupMember).where(GroupMember.group_id == group_id)
    )
    assert remaining.all() == []
