import os

import redis.asyncio as redis

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")

# Un seul client partagé par l'instance (il gère son propre pool de connexions).
# socket_timeout doit rester plus long que l'attente d'un XREAD bloquant (voir stream_consumer.py).
client = redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=2, socket_timeout=15)
