from redis_client import client
from stream_consumer import STREAM

MAX_REPLAY = 1000


async def events_since(last_id: str, channel_ids: set[str]):
    """Événements publiés après last_id pour ces salons, ou None si le rejeu est impossible."""
    first = await client.xrange(STREAM, min="-", max="+", count=1)
    if not first:
        return []

    if _before(last_id, first[0][0]):
        return None
    entries = await client.xrange(STREAM, min=f"({last_id}", max="+", count=MAX_REPLAY + 1)
    if len(entries) > MAX_REPLAY:
        return None
    return [(i, f) for i, f in entries if f["channel_id"] in channel_ids]


def _before(a: str, b: str) -> bool:
    """a < b pour deux ids de stream "ms-seq"."""
    return tuple(map(int, a.split("-"))) < tuple(map(int, b.split("-")))