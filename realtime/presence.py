import time

from redis_client import client

# La présence est stockée dans Redis, donc partagée par toutes les instances de Realtime.
# Pour chaque utilisateur : un sorted set "presence:<user_id>" qui contient une entrée par
# connexion WebSocket ouverte, avec comme score l'heure jusqu'à laquelle elle est valable.
# Si une instance plante sans prévenir, ses entrées expirent seules après PRESENCE_TTL.
# Clé = id interne de l'utilisateur (celui de Core), pour que le front puisse le comparer aux author_id.
PRESENCE_TTL = 90  # secondes ; le client envoie un ping au moins toutes les 60 s


def _key(user_id: str) -> str:
    return f"presence:{user_id}"


async def touch(user_id: str, connection_id: str) -> bool:
    """Déclare la connexion vivante pour PRESENCE_TTL secondes (à la connexion et à chaque message)."""
    key = _key(user_id)
    async with client.pipeline(transaction=False) as pipe:
        now = time.time()
        pipe.zcount(key, now, "+inf")
        pipe.zadd(key, {connection_id: now + PRESENCE_TTL})
        pipe.expire(key, PRESENCE_TTL)
        result = await pipe.execute()
    
    return result[0] == 0


async def disconnected(user_id: str, connection_id: str) -> bool:
    key = _key(user_id)
    async with client.pipeline(transaction=False) as pipe:
        pipe.zrem(key, connection_id)
        pipe.zcount(key, time.time(), "+inf")
        result = await pipe.execute()
    return result[1] == 0


async def online_among(user_ids: list[str]) -> list[str]:
    """Parmi les ids donnés, renvoie ceux qui ont au moins une connexion encore valable."""
    if not user_ids:
        return []
    now = time.time()
    async with client.pipeline(transaction=False) as pipe:
        for user_id in user_ids:
            pipe.zcount(_key(user_id), now, "+inf")
        counts = await pipe.execute()
    return [u for u, n in zip(user_ids, counts) if n > 0]
