from collections import Counter

# État en mémoire : valable pour une seule instance de Realtime.
# Clé = id interne de l'utilisateur (celui de Core), pour que le front puisse le comparer aux author_id.
_connections: Counter[str] = Counter()


def connected(user_id: str) -> None:
    _connections[user_id] += 1


def disconnected(user_id: str) -> None:
    _connections[user_id] -= 1
    if _connections[user_id] <= 0:
        del _connections[user_id]


def is_online(user_id: str) -> bool:
    return _connections[user_id] > 0


def online_among(user_ids: list[str]) -> list[str]:
    return [u for u in user_ids if is_online(u)]
