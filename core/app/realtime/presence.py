from collections import Counter
from uuid import UUID

# État en mémoire : valable pour une seule instance du backend.
_connections: Counter[UUID] = Counter()


def connected(user_id: UUID) -> None:
    _connections[user_id] += 1


def disconnected(user_id: UUID) -> None:
    _connections[user_id] -= 1
    if _connections[user_id] <= 0:
        del _connections[user_id]


def is_online(user_id: UUID) -> bool:
    return _connections[user_id] > 0


def online_count() -> int:
    return len(_connections)
