import os

import redis.asyncio as redis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

# Un seul client partagé par l'instance (il gère son propre pool de connexions).
client = redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=2)
