import uuid


def ids(n: int) -> list[uuid.UUID]:
    return [uuid.uuid7() for _ in range(n)]
