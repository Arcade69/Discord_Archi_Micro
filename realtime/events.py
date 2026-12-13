import json
import logging

from redis.exceptions import RedisError

from redis_client import client
from stream_consumer import STREAM

logger = logging.getLogger("realtime.events")

STREAM_MAXLEN = 10_000 


async def publish(channel_id: str, event_type: str, data: dict) -> None:
    fields = {"channel_id": channel_id, "type": event_type, "data": json.dumps(data)}
    try:
        await client.xadd(STREAM, fields, maxlen=STREAM_MAXLEN, approximate=True)
    except RedisError as exc:
        logger.warning("événement %s non publié dans redis : %s", event_type, exc)