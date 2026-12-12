import asyncio
import json
import logging

from redis.exceptions import RedisError

import subscribers
from observability import request_id_var
from redis_client import client

logger = logging.getLogger("realtime.stream")

# Même nom que dans core/app/event_bus.py
STREAM = "discord:events"
BLOCK_MS = 5000  # attente maximale d'un XREAD avant de reboucler


async def _current_last_id() -> str:
    """Id du dernier événement du stream, ou "0-0" si le stream est vide."""
    last = await client.xrevrange(STREAM, count=1)
    return last[0][0] if last else "0-0"


async def consume_forever() -> None:
    """Lit le stream Redis et pousse chaque événement aux abonnés de cette instance.

    Chaque instance lit TOUT le stream avec XREAD (pas de consumer group partagé) :
    un abonné peut être connecté à n'importe quelle instance, donc toutes doivent tout voir.
    On part du dernier événement existant au démarrage, puis on suit l'id du dernier lu :
    ainsi, après une erreur passagère, on reprend là où on s'était arrêté sans rien perdre.
    """
    last_id = None
    while True:
        try:
            if last_id is None:
                last_id = await _current_last_id()
            result = await client.xread({STREAM: last_id}, block=BLOCK_MS, count=100)
        except asyncio.CancelledError:
            raise
        except RedisError as exc:
            logger.warning("lecture du stream impossible, nouvel essai dans 1 s : %s", exc)
            await asyncio.sleep(1)
            continue
        for _stream, entries in result or []:
            for entry_id, fields in entries:
                last_id = entry_id
                # Les logs écrits pendant la diffusion portent le request_id de la requête Core d'origine.
                token = request_id_var.set(fields.get("request_id"))
                try:
                    data = json.loads(fields["data"])
                    sent = await subscribers.broadcast(
                        entry_id, fields["channel_id"], fields["type"], data
                    )
                    # Jamais le contenu de l'événement : seulement son type et le nombre d'abonnés.
                    logger.info("événement %s diffusé à %d abonné(s)", fields["type"], sent)
                    if fields["type"] in {"member.left", "member.kicked"}:
                        subscribers.unsubscribe_user(
                            fields["channel_id"], data["member"]["id"]
                        )
                    elif fields["type"] in {"channel.deleted", "server.deleted"}:
                        subscribers.unsubscribe_channel(fields["channel_id"])
                except (KeyError, ValueError):
                    logger.warning("événement %s mal formé, ignoré", entry_id)
                finally:
                    request_id_var.reset(token)
