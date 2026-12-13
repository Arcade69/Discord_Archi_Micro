import asyncio
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

import asyncpg
import redis.asyncio as redis


BASE_URL = "http://localhost:8000"
RUN_ID = f"core-test-{int(time.time())}-{uuid4().hex[:8]}"
OWNER_UID = f"{RUN_ID}-owner"
MEMBER_UID = f"{RUN_ID}-member"
OUTSIDER_UID = f"{RUN_ID}-outsider"
KEEP_TEST_DATA = os.environ.get("KEEP_TEST_DATA", "0").lower() in {"1", "true", "yes", "on"}
OWNER_USERNAME = f"owner-{uuid4().hex[:8]}"
MEMBER_USERNAME = f"member-{uuid4().hex[:8]}"
OUTSIDER_USERNAME = f"outsider-{uuid4().hex[:8]}"
tested_operations: set[tuple[str, str]] = set()


class TestFailure(RuntimeError):
    pass


def check(condition: bool, message: str) -> None:
    if not condition:
        raise TestFailure(message)


def headers(uid: str | None = None) -> dict[str, str]:
    result = {"Content-Type": "application/json"}
    if uid is not None:
        result["X-User-Id"] = uid
    return result


def request(
    method: str,
    url: str,
    route: str,
    *,
    uid: str | None = None,
    body: dict[str, Any] | None = None,
    extra_headers: dict[str, str] | None = None,
    expected_status: int | set[int] = 200,
    include_status: bool = False,
) -> Any:
    tested_operations.add((method.upper(), route))
    request_headers = headers(uid)
    if extra_headers:
        request_headers.update(extra_headers)
    payload = json.dumps(body).encode() if body is not None else None
    req = Request(f"{BASE_URL}{url}", data=payload, headers=request_headers, method=method)

    try:
        with urlopen(req, timeout=10) as response:
            status = response.status
            raw = response.read()
    except HTTPError as error:
        status = error.code
        raw = error.read()
    except URLError as error:
        raise TestFailure(f"{method} {url}: impossible de joindre le Core ({error})") from error

    parsed = json.loads(raw) if raw else None
    allowed_statuses = {expected_status} if isinstance(expected_status, int) else expected_status
    if status not in allowed_statuses:
        raise TestFailure(
            f"{method} {url}: statut {status}, attendu {sorted(allowed_statuses)}, réponse={parsed}"
        )
    return (parsed, status) if include_status else parsed


async def database_check(pool: asyncpg.Pool, query: str, *args: Any, label: str) -> Any:
    value = await pool.fetchval(query, *args)
    if value in (None, False, 0):
        raise TestFailure(f"Contrôle SQL échoué: {label}")
    return value


async def cleanup(pool: asyncpg.Pool) -> None:
    async with pool.acquire() as connection:
        async with connection.transaction():
            await connection.execute(
                """
                DELETE FROM servers
                WHERE owner_id IN (
                    SELECT id FROM users WHERE firebase_uid = ANY($1::text[])
                )
                """,
                [OWNER_UID, MEMBER_UID, OUTSIDER_UID],
            )
            await connection.execute(
                "DELETE FROM users WHERE firebase_uid = ANY($1::text[])",
                [OWNER_UID, MEMBER_UID, OUTSIDER_UID],
            )


async def member_joined_event_count(client: redis.Redis, server_id: str, user_id: str) -> int:
    return await member_event_count(client, "member.joined", server_id, user_id)


async def member_left_event_count(client: redis.Redis, server_id: str, user_id: str) -> int:
    return await member_event_count(client, "member.left", server_id, user_id)


async def member_event_count(
    client: redis.Redis, event_type: str, server_id: str, user_id: str
) -> int:
    entries = await client.xrevrange("discord:events", count=100)
    count = 0
    for _event_id, fields in entries:
        if fields.get("type") != event_type:
            continue
        data = json.loads(fields["data"])
        if data.get("server_id") == server_id and data.get("member", {}).get("id") == user_id:
            count += 1
    return count


async def channel_event_count(
    client: redis.Redis, event_type: str, channel_id: str
) -> int:
    entries = await client.xrevrange("discord:events", count=100)
    count = 0
    for _event_id, fields in entries:
        if fields.get("type") != event_type:
            continue
        if json.loads(fields["data"]).get("id") == channel_id:
            count += 1
    return count


async def entity_event_count(client: redis.Redis, event_type: str, entity_id: str) -> int:
    entries = await client.xrevrange("discord:events", count=100)
    return sum(
        1
        for _event_id, fields in entries
        if fields.get("type") == event_type
        and json.loads(fields["data"]).get("id") == entity_id
    )


async def run() -> None:
    database_url = os.environ.get("DATABASE_URL")
    redis_url = os.environ.get("REDIS_URL")
    if not database_url:
        raise TestFailure("DATABASE_URL est absent dans le conteneur core.")
    if not redis_url:
        raise TestFailure("REDIS_URL est absent dans le conteneur core.")

    pool = await asyncpg.create_pool(database_url, min_size=1, max_size=2)
    redis_client = redis.from_url(redis_url, decode_responses=True)
    succeeded = False
    try:
        for path in ("/health", "/health/live"):
            live = request("GET", path, path)
            check(live == {"status": "ok"}, f"La sonde {path} est invalide.")

        for path in ("/ready", "/health/ready"):
            ready = request("GET", path, path)
            check(
                ready == {"status": "ok", "checks": {"postgres": "ok", "redis": "ok"}},
                f"La sonde {path} est invalide.",
            )

        request("GET", "/servers", "/servers", expected_status=401)
        request("GET", "/me", "/me", uid=OWNER_UID, expected_status=403)
        invalid_username = request(
            "GET",
            "/usernames/ab/available",
            "/usernames/{username}/available",
        )
        check(invalid_username == {"available": False}, "Un pseudo invalide est annoncé disponible.")
        invalid_registration = request(
            "POST",
            "/register",
            "/register",
            uid=f"{RUN_ID}-invalid",
            body={"username": "ab"},
            expected_status=422,
        )
        check(
            invalid_registration["error"]["code"] == "validation_error",
            "L'inscription avec un pseudo invalide n'est pas normalisée.",
        )

        for uid, username in (
            (OWNER_UID, OWNER_USERNAME),
            (MEMBER_UID, MEMBER_USERNAME),
            (OUTSIDER_UID, OUTSIDER_USERNAME),
        ):
            availability = request(
                "GET",
                f"/usernames/{username}/available",
                "/usernames/{username}/available",
            )
            check(availability == {"available": True}, f"Le nom {username} devrait être disponible.")
            request(
                "POST",
                "/register",
                "/register",
                uid=uid,
                body={"username": username},
                expected_status=201,
            )

        owner = request("GET", "/me", "/me", uid=OWNER_UID)
        member = request("GET", "/me", "/me", uid=MEMBER_UID)
        outsider = request("GET", "/me", "/me", uid=OUTSIDER_UID)
        owner_id = owner["id"]
        member_id = member["id"]
        outsider_id = outsider["id"]

        unavailable = request(
            "GET",
            f"/usernames/{OWNER_USERNAME.upper()}/available",
            "/usernames/{username}/available",
        )
        check(
            unavailable == {"available": False},
            "La disponibilité du pseudo n'est pas insensible à la casse.",
        )
        duplicate_account = request(
            "POST",
            "/register",
            "/register",
            uid=OWNER_UID,
            body={"username": f"duplicate-{uuid4().hex[:8]}"},
            expected_status=409,
        )
        check(
            duplicate_account["error"]["code"] == "already_registered",
            "Une seconde inscription du même compte n'est pas refusée.",
        )
        duplicate_username = request(
            "PATCH",
            "/me/username",
            "/me/username",
            uid=OUTSIDER_UID,
            body={"username": OWNER_USERNAME.upper()},
            expected_status=409,
        )
        check(
            duplicate_username["error"]["code"] == "username_taken",
            "Un pseudo déjà pris avec une autre casse n'est pas refusé.",
        )

        outsider_username_updated = f"{OUTSIDER_USERNAME}-updated"
        updated_profile = request(
            "PATCH",
            "/me/username",
            "/me/username",
            uid=OUTSIDER_UID,
            body={"username": outsider_username_updated},
        )
        check(
            updated_profile["username"] == outsider_username_updated,
            "Le pseudo de l'utilisateur n'a pas été modifié.",
        )
        await database_check(
            pool,
            "SELECT username = $2 FROM users WHERE id = $1::uuid",
            outsider_id,
            outsider_username_updated,
            label="nouveau pseudo écrit dans users",
        )

        await database_check(
            pool,
            """
            SELECT count(*) = 3 FROM users
            WHERE firebase_uid = ANY($1::text[])
              AND username IS NOT NULL
            """,
            [OWNER_UID, MEMBER_UID, OUTSIDER_UID],
            label="les trois profils /register sont écrits dans users",
        )
        await database_check(
            pool,
            """
            SELECT NOT EXISTS (
                SELECT 1
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = 'users'
                  AND column_name = 'email'
            )
            """,
            label="la table users ne contient plus de colonne email",
        )

        server = request(
            "POST",
            "/servers",
            "/servers",
            uid=OWNER_UID,
            body={"name": f"Serveur {RUN_ID}"},
            expected_status=201,
        )
        server_id = server["id"]
        check(len(server["channels"]) == 1, "La création du serveur doit créer un salon.")
        general_channel_id = server["channels"][0]["id"]
        check(
            await entity_event_count(redis_client, "server.created", server_id) == 1,
            "server.created n'est pas publié lors de la création.",
        )

        await database_check(
            pool,
            """
            SELECT
                EXISTS (SELECT 1 FROM servers WHERE id = $1 AND owner_id = $2::uuid)
                AND EXISTS (
                    SELECT 1 FROM server_members
                    WHERE server_id = $1 AND user_id = $2::uuid AND role = 'owner'
                )
                AND EXISTS (
                    SELECT 1 FROM channels
                    WHERE server_id = $1 AND name = 'general'
                )
            """,
            server_id,
            owner_id,
            label="serveur, propriétaire et salon general écrits atomiquement",
        )

        owner_servers = request("GET", "/servers", "/servers", uid=OWNER_UID)
        check(any(item["id"] == server_id for item in owner_servers), "Le serveur n'est pas listé.")

        channels = request(
            "GET",
            f"/servers/{server_id}/channels",
            "/servers/{server_id}/channels",
            uid=OWNER_UID,
        )
        check(any(item["id"] == general_channel_id for item in channels), "general n'est pas listé.")

        created_channel = request(
            "POST",
            f"/servers/{server_id}/channels",
            "/servers/{server_id}/channels",
            uid=OWNER_UID,
            body={"name": "tests"},
            expected_status=201,
        )
        channel_id = created_channel["id"]
        await database_check(
            pool,
            "SELECT EXISTS (SELECT 1 FROM channels WHERE id = $1 AND server_id = $2)",
            channel_id,
            server_id,
            label="nouveau salon présent en base",
        )
        check(
            await channel_event_count(redis_client, "channel.created", channel_id) == 2,
            "channel.created n'est pas diffusé aux salons du serveur.",
        )
        duplicate_channel = request(
            "POST",
            f"/servers/{server_id}/channels",
            "/servers/{server_id}/channels",
            uid=OWNER_UID,
            body={"name": "tests"},
            expected_status=409,
        )
        check(
            duplicate_channel["error"]["code"] == "conflict",
            "Un nom de salon dupliqué n'est pas refusé.",
        )

        request(
            "GET",
            f"/servers/{server_id}/channels",
            "/servers/{server_id}/channels",
            uid=MEMBER_UID,
            expected_status=404,
        )
        request(
            "POST",
            f"/servers/{server_id}/channels",
            "/servers/{server_id}/channels",
            uid=MEMBER_UID,
            body={"name": "interdit"},
            expected_status=404,
        )

        invitation = request(
            "POST",
            f"/servers/{server_id}/invitations",
            "/servers/{server_id}/invitations",
            uid=OWNER_UID,
            body={"expires_in_seconds": 300, "max_uses": 2},
            expected_status=201,
        )
        code = invitation["code"]
        await database_check(
            pool,
            """
            SELECT EXISTS (
                SELECT 1 FROM invitations
                WHERE code = $1 AND server_id = $2 AND created_by = $3::uuid AND uses = 0
            )
            """,
            code,
            server_id,
            owner_id,
            label="invitation présente en base",
        )
        invitation_by_member = request(
            "POST",
            f"/servers/{server_id}/invitations",
            "/servers/{server_id}/invitations",
            uid=OUTSIDER_UID,
            body={},
            expected_status=404,
        )
        check(
            invitation_by_member["error"]["code"] == "not_found",
            "Un utilisateur externe peut créer une invitation.",
        )
        invalid_invitation = request(
            "POST",
            "/invitations/join",
            "/invitations/join",
            uid=OUTSIDER_UID,
            body={"code": "invitation-inexistante"},
            expected_status=404,
        )
        check(
            invalid_invitation["error"]["code"] == "invalid_invitation",
            "Une invitation inexistante n'est pas normalisée.",
        )

        joined = request(
            "POST",
            "/invitations/join",
            "/invitations/join",
            uid=MEMBER_UID,
            body={"code": code},
        )
        check(joined["server_id"] == server_id, "L'invitation rejoint le mauvais serveur.")
        await database_check(
            pool,
            """
            SELECT
                EXISTS (
                    SELECT 1 FROM server_members
                    WHERE server_id = $1 AND user_id = $2::uuid AND role = 'member'
                )
                AND EXISTS (
                    SELECT 1 FROM invitations WHERE code = $3 AND uses = 1
                )
            """,
            server_id,
            member_id,
            code,
            label="membre ajouté et invitation consommée en base",
        )
        member_joined_events = await member_joined_event_count(redis_client, server_id, member_id)
        check(member_joined_events == 2, "member.joined n'est pas publié sur les deux salons.")

        exhausted = request(
            "POST",
            f"/servers/{server_id}/invitations",
            "/servers/{server_id}/invitations",
            uid=OWNER_UID,
            body={"max_uses": 1},
            expected_status=201,
        )
        request(
            "POST",
            "/invitations/join",
            "/invitations/join",
            uid=OUTSIDER_UID,
            body={"code": exhausted["code"]},
        )
        limited_invitation = request(
            "POST",
            "/invitations/join",
            "/invitations/join",
            uid=MEMBER_UID,
            body={"code": exhausted["code"]},
            expected_status=200,
        )
        check(
            limited_invitation["server_id"] == server_id,
            "Un membre existant ne rejoint plus le serveur avec une invitation.",
        )
        request(
            "DELETE",
            f"/servers/{server_id}/members/{outsider_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=OWNER_UID,
            expected_status=204,
        )
        exhausted_invitation_error = request(
            "POST",
            "/invitations/join",
            "/invitations/join",
            uid=OUTSIDER_UID,
            body={"code": exhausted["code"]},
            expected_status=404,
        )
        check(
            exhausted_invitation_error["error"]["code"] == "invalid_invitation",
            "Une invitation épuisée peut encore être utilisée.",
        )

        joined_again = request(
            "POST",
            "/invitations/join",
            "/invitations/join",
            uid=MEMBER_UID,
            body={"code": code},
        )
        check(joined_again["server_id"] == server_id, "Le rejeu rejoint le mauvais serveur.")
        await database_check(
            pool,
            """
            SELECT
                (SELECT count(*) FROM server_members WHERE server_id = $1 AND user_id = $2::uuid) = 1
                AND (SELECT uses FROM invitations WHERE code = $3) = 1
            """,
            server_id,
            member_id,
            code,
            label="rejouer une invitation ne duplique ni le membre ni son utilisation",
        )
        check(
            await member_joined_event_count(redis_client, server_id, member_id) == member_joined_events,
            "Le rejeu d'invitation publie un second événement member.joined.",
        )

        members = request(
            "GET",
            f"/servers/{server_id}/members",
            "/servers/{server_id}/members",
            uid=MEMBER_UID,
        )
        check(
            {item["id"] for item in members} == {owner_id, member_id},
            "La liste des membres est incomplète ou contient un utilisateur non membre.",
        )
        self_kick = request(
            "DELETE",
            f"/servers/{server_id}/members/{owner_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=OWNER_UID,
            expected_status=400,
        )
        check(
            self_kick["error"]["code"] == "self_kick",
            "Un propriétaire peut s'expulser lui-même.",
        )
        self_role_change = request(
            "PATCH",
            f"/servers/{server_id}/members/{owner_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=OWNER_UID,
            body={"role": "member"},
            expected_status=400,
        )
        check(
            self_role_change["error"]["code"] == "self_role_change",
            "Un propriétaire peut changer son propre rôle.",
        )
        invalid_role = request(
            "PATCH",
            f"/servers/{server_id}/members/{member_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=OWNER_UID,
            body={"role": "administrator"},
            expected_status=422,
        )
        check(
            invalid_role["error"]["code"] == "validation_error",
            "Un rôle inconnu n'est pas refusé.",
        )

        disposable_channel = request(
            "POST",
            f"/servers/{server_id}/channels",
            "/servers/{server_id}/channels",
            uid=OWNER_UID,
            body={"name": "temporary"},
            expected_status=201,
        )
        disposable_channel_id = disposable_channel["id"]
        second_server = request(
            "POST",
            "/servers",
            "/servers",
            uid=OWNER_UID,
            body={"name": f"Autre serveur {RUN_ID}"},
            expected_status=201,
        )
        second_server_id = second_server["id"]
        request(
            "PATCH",
            f"/servers/{second_server_id}",
            "/servers/{server_id}",
            uid=MEMBER_UID,
            body={"name": "renommage interdit"},
            expected_status=404,
        )
        renamed_server = request(
            "PATCH",
            f"/servers/{second_server_id}",
            "/servers/{server_id}",
            uid=OWNER_UID,
            body={"name": f"Serveur renommé {RUN_ID}"},
        )
        check(
            renamed_server["name"] == f"Serveur renommé {RUN_ID}",
            "Le serveur n'a pas été renommé.",
        )
        check(
            await entity_event_count(redis_client, "server.updated", second_server_id) == 1,
            "server.updated n'est pas diffusé.",
        )
        request(
            "PATCH",
            f"/servers/{second_server_id}/channels/{disposable_channel_id}",
            "/servers/{server_id}/channels/{channel_id}",
            uid=OWNER_UID,
            body={"name": "hors-serveur"},
            expected_status=404,
        )
        request(
            "DELETE",
            f"/servers/{second_server_id}/channels/{disposable_channel_id}",
            "/servers/{server_id}/channels/{channel_id}",
            uid=OWNER_UID,
            expected_status=404,
        )
        await database_check(
            pool,
            "SELECT name = 'temporary' FROM channels WHERE id = $1",
            disposable_channel_id,
            label="un owner ne peut pas modifier un salon hors du serveur ciblé",
        )
        renamed_channel = request(
            "PATCH",
            f"/servers/{server_id}/channels/{disposable_channel_id}",
            "/servers/{server_id}/channels/{channel_id}",
            uid=OWNER_UID,
            body={"name": "renamed"},
        )
        check(renamed_channel["name"] == "renamed", "Le salon n'a pas été renommé.")
        await database_check(
            pool,
            "SELECT name = 'renamed' FROM channels WHERE id = $1",
            disposable_channel_id,
            label="renommage du salon écrit en base",
        )
        check(
            await channel_event_count(redis_client, "channel.updated", disposable_channel_id) == 3,
            "channel.updated n'est pas diffusé aux salons du serveur.",
        )
        request(
            "DELETE",
            f"/servers/{server_id}/channels/{disposable_channel_id}",
            "/servers/{server_id}/channels/{channel_id}",
            uid=OWNER_UID,
            expected_status=204,
        )
        await database_check(
            pool,
            "SELECT NOT EXISTS (SELECT 1 FROM channels WHERE id = $1)",
            disposable_channel_id,
            label="salon supprimé de la base",
        )
        check(
            await channel_event_count(redis_client, "channel.deleted", disposable_channel_id) == 3,
            "channel.deleted n'est pas diffusé aux salons du serveur.",
        )

        joined_outsider = request(
            "POST",
            "/invitations/join",
            "/invitations/join",
            uid=OUTSIDER_UID,
            body={"code": code},
        )
        check(joined_outsider["server_id"] == server_id, "L'utilisateur externe rejoint le mauvais serveur.")
        request(
            "PATCH",
            f"/servers/{server_id}/members/{outsider_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=MEMBER_UID,
            body={"role": "owner"},
            expected_status=403,
        )
        promoted = request(
            "PATCH",
            f"/servers/{server_id}/members/{outsider_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=OWNER_UID,
            body={"role": "owner"},
        )
        check("message" in promoted, "La réponse de promotion ne contient aucun résultat.")
        await database_check(
            pool,
            "SELECT role = 'owner' FROM server_members WHERE server_id = $1 AND user_id = $2::uuid",
            server_id,
            outsider_id,
            label="promotion du membre écrite en base",
        )
        demoted = request(
            "PATCH",
            f"/servers/{server_id}/members/{outsider_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=OWNER_UID,
            body={"role": "member"},
        )
        check("message" in demoted, "La réponse de rétrogradation ne contient aucun résultat.")
        await database_check(
            pool,
            "SELECT role = 'member' FROM server_members WHERE server_id = $1 AND user_id = $2::uuid",
            server_id,
            outsider_id,
            label="rétrogradation du membre écrite en base",
        )
        request(
            "DELETE",
            f"/servers/{server_id}/members/{outsider_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=MEMBER_UID,
            expected_status=403,
        )
        outsider_kicked_events = await member_event_count(
            redis_client, "member.kicked", server_id, outsider_id
        )
        request(
            "DELETE",
            f"/servers/{server_id}/members/{outsider_id}",
            "/servers/{server_id}/members/{user_id}",
            uid=OWNER_UID,
            expected_status=204,
        )
        await database_check(
            pool,
            """
            SELECT NOT EXISTS (
                SELECT 1 FROM server_members WHERE server_id = $1 AND user_id = $2::uuid
            )
            """,
            server_id,
            outsider_id,
            label="membre exclu retiré de server_members",
        )
        check(
            await member_event_count(redis_client, "member.kicked", server_id, outsider_id)
            == outsider_kicked_events + 2,
            "member.kicked n'est pas diffusé sur les salons du serveur.",
        )

        request(
            "DELETE",
            f"/servers/{second_server_id}",
            "/servers/{server_id}",
            uid=MEMBER_UID,
            expected_status=404,
        )
        request(
            "DELETE",
            f"/servers/{second_server_id}",
            "/servers/{server_id}",
            uid=OWNER_UID,
            expected_status=204,
        )
        await database_check(
            pool,
            "SELECT NOT EXISTS (SELECT 1 FROM servers WHERE id = $1)",
            second_server_id,
            label="serveur supprimé de la base",
        )
        check(
            await entity_event_count(redis_client, "server.deleted", second_server_id) == 1,
            "server.deleted n'est pas diffusé.",
        )

        member_servers = request("GET", "/servers", "/servers", uid=MEMBER_UID)
        check(any(item["id"] == server_id for item in member_servers), "Le serveur rejoint n'est pas listé.")

        access = request(
            "GET",
            f"/internal/channels/{channel_id}/access",
            "/internal/channels/{channel_id}/access",
            uid=MEMBER_UID,
        )
        check(access["server_id"] == server_id, "Le contrôle interne retourne le mauvais serveur.")
        request(
            "GET",
            f"/internal/channels/{channel_id}/access",
            "/internal/channels/{channel_id}/access",
            uid=OUTSIDER_UID,
            expected_status=404,
        )

        member_server_ids = request(
            "GET",
            "/internal/users/me/servers",
            "/internal/users/me/servers",
            uid=MEMBER_UID,
        )
        check(
            server_id in member_server_ids["server_ids"],
            "La liste interne des serveurs ne contient pas le serveur du membre.",
        )
        outsider_server_ids = request(
            "GET",
            "/internal/users/me/servers",
            "/internal/users/me/servers",
            uid=OUTSIDER_UID,
        )
        check(
            server_id not in outsider_server_ids["server_ids"],
            "La liste interne des serveurs contient un serveur dont l'utilisateur est exclu.",
        )
        request(
            "GET",
            "/internal/users/me/servers",
            "/internal/users/me/servers",
            expected_status=401,
        )
        request(
            "GET",
            "/internal/users/me/servers",
            "/internal/users/me/servers",
            uid=f"{RUN_ID}-ghost",
            expected_status=403,
        )

        server_access = request(
            "GET",
            f"/internal/servers/{server_id}/access",
            "/internal/servers/{server_id}/access",
            uid=MEMBER_UID,
        )
        check(
            server_access["server_id"] == server_id,
            "Le contrôle d'accès serveur retourne le mauvais serveur.",
        )
        request(
            "GET",
            f"/internal/servers/{server_id}/access",
            "/internal/servers/{server_id}/access",
            uid=OUTSIDER_UID,
            expected_status=404,
        )
        request(
            "GET",
            f"/internal/servers/{uuid4()}/access",
            "/internal/servers/{server_id}/access",
            uid=MEMBER_UID,
            expected_status=404,
        )

        missing_key_error = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message sans clé"},
            expected_status=422,
        )
        check(
            missing_key_error["error"]["code"] == "validation_error"
            and missing_key_error["error"]["request_id"],
            "L'absence d'Idempotency-Key n'est pas normalisée.",
        )
        invalid_key_error = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message avec clé invalide"},
            extra_headers={"Idempotency-Key": "clé avec espaces"},
            expected_status=422,
        )
        check(
            invalid_key_error["error"]["code"] == "validation_error",
            "Le format invalide d'Idempotency-Key n'est pas refusé.",
        )
        oversized_key_error = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message avec clé trop longue"},
            extra_headers={"Idempotency-Key": "x" * 129},
            expected_status=422,
        )
        check(
            oversized_key_error["error"]["code"] == "validation_error",
            "Une Idempotency-Key supérieure à 128 caractères n'est pas refusée.",
        )
        empty_message = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "   "},
            extra_headers={"Idempotency-Key": f"empty-{uuid4()}"},
            expected_status=422,
        )
        check(
            empty_message["error"]["code"] == "validation_error",
            "Un message composé uniquement d'espaces n'est pas refusé.",
        )
        oversized_message = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "x" * 4001},
            extra_headers={"Idempotency-Key": f"oversized-{uuid4()}"},
            expected_status=422,
        )
        check(
            oversized_message["error"]["code"] == "validation_error",
            "Un message de plus de 4000 caractères n'est pas refusé.",
        )
        outsider_message = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=OUTSIDER_UID,
            body={"content": "Accès interdit"},
            extra_headers={"Idempotency-Key": f"outsider-{uuid4()}"},
            expected_status=404,
        )
        check(
            outsider_message["error"]["code"] == "not_found",
            "Un non-membre peut écrire dans le salon.",
        )

        key = f"message-{uuid4()}"
        created_message = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message de test initial"},
            extra_headers={"Idempotency-Key": key},
            expected_status=201,
        )
        message_id = created_message["id"]
        replayed_message = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message de test initial"},
            extra_headers={"Idempotency-Key": key},
        )
        check(
            replayed_message == created_message,
            "Le rejeu d'idempotence ne retourne pas la réponse initiale.",
        )
        conflict_error = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Contenu différent avec la même clé"},
            extra_headers={"Idempotency-Key": key},
            expected_status=409,
        )
        check(
            conflict_error["error"]["code"] == "idempotency_conflict",
            "La réutilisation de clé avec un autre contenu n'est pas signalée.",
        )
        channel_conflict_error = request(
            "POST",
            f"/channels/{general_channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message de test initial"},
            extra_headers={"Idempotency-Key": key},
            expected_status=409,
        )
        check(
            channel_conflict_error["error"]["code"] == "idempotency_conflict",
            "La réutilisation de clé dans un autre salon n'est pas signalée.",
        )

        await database_check(
            pool,
            """
            SELECT count(*) = 1
            FROM messages m
            JOIN idempotency_keys k ON k.message_id = m.id
            WHERE m.id = $1 AND k.user_id = $2::uuid AND k.key = $3
              AND m.content = 'Message de test initial'
              AND m.deleted_at IS NULL
              AND k.response_json ->> 'content' = 'Message de test initial'
            """,
            message_id,
            member_id,
            key,
            label="un seul message et sa clé d'idempotence sont écrits",
        )

        history = request(
            "GET",
            f"/channels/{channel_id}/messages?limit=10",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
        )
        check(
            len(history["messages"]) == 1 and history["messages"][0]["id"] == message_id,
            "L'historique ne contient pas le message créé.",
        )
        other_user_edit = request(
            "PATCH",
            f"/messages/{message_id}",
            "/messages/{message_id}",
            uid=OWNER_UID,
            body={"content": "Modification par un autre utilisateur"},
            expected_status=404,
        )
        check(
            other_user_edit["error"]["code"] == "not_found",
            "Un non-auteur peut modifier le message.",
        )
        other_user_delete = request(
            "DELETE",
            f"/messages/{message_id}",
            "/messages/{message_id}",
            uid=OWNER_UID,
            expected_status=404,
        )
        check(
            other_user_delete["error"]["code"] == "not_found",
            "Un non-auteur peut supprimer le message.",
        )
        invalid_cursor = request(
            "GET",
            f"/channels/{channel_id}/messages?cursor=invalid",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            expected_status=400,
        )
        check(
            invalid_cursor["error"]["code"] == "invalid_cursor",
            "Un curseur invalide n'est pas refusé.",
        )
        outsider_history = request(
            "GET",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=OUTSIDER_UID,
            expected_status=404,
        )
        check(
            outsider_history["error"]["code"] == "not_found",
            "Un non-membre peut lire l'historique.",
        )

        edited = request(
            "PATCH",
            f"/messages/{message_id}",
            "/messages/{message_id}",
            uid=MEMBER_UID,
            body={"content": "Message de test modifié"},
        )
        check(edited["edited_at"] is not None, "Le message modifié ne renseigne pas edited_at.")
        check(
            await entity_event_count(redis_client, "message.updated", message_id) == 1,
            "message.updated n'est pas publié après modification.",
        )
        replay_after_edit = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message de test initial"},
            extra_headers={"Idempotency-Key": key},
        )
        check(
            replay_after_edit == created_message,
            "Le rejeu après modification ne retourne pas la réponse initiale.",
        )
        await database_check(
            pool,
            """
            SELECT content = 'Message de test modifié' AND edited_at IS NOT NULL
            FROM messages WHERE id = $1
            """,
            message_id,
            label="contenu modifié et edited_at écrits",
        )
        second_message = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message de pagination 2"},
            extra_headers={"Idempotency-Key": f"pagination-2-{uuid4()}"},
            expected_status=201,
        )
        third_message = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message de pagination 3"},
            extra_headers={"Idempotency-Key": f"pagination-3-{uuid4()}"},
            expected_status=201,
        )
        first_page = request(
            "GET",
            f"/channels/{channel_id}/messages?limit=2",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
        )
        check(
            [item["id"] for item in first_page["messages"]]
            == [third_message["id"], second_message["id"]],
            "La première page n'est pas ordonnée par message le plus récent.",
        )
        check(first_page["next_cursor"] is not None, "La pagination ne retourne pas de curseur suivant.")
        second_page = request(
            "GET",
            (
                f"/channels/{channel_id}/messages?limit=2"
                f"&cursor={first_page['next_cursor']}"
            ),
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
        )
        check(
            [item["id"] for item in second_page["messages"]] == [message_id],
            "La deuxième page ne reprend pas après le curseur.",
        )
        check(second_page["next_cursor"] is None, "La dernière page annonce une page supplémentaire.")

        request(
            "DELETE",
            f"/messages/{message_id}",
            "/messages/{message_id}",
            uid=MEMBER_UID,
            expected_status=204,
        )
        await database_check(
            pool,
            "SELECT deleted_at IS NOT NULL FROM messages WHERE id = $1",
            message_id,
            label="suppression logique écrite dans deleted_at",
        )
        check(
            await entity_event_count(redis_client, "message.deleted", message_id) == 1,
            "message.deleted n'est pas publié après suppression.",
        )
        history_after_delete = request(
            "GET",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
        )
        check(
            message_id not in {item["id"] for item in history_after_delete["messages"]},
            "Le message supprimé apparaît encore.",
        )
        replay_after_delete = request(
            "POST",
            f"/channels/{channel_id}/messages",
            "/channels/{channel_id}/messages",
            uid=MEMBER_UID,
            body={"content": "Message de test initial"},
            extra_headers={"Idempotency-Key": key},
        )
        check(
            replay_after_delete == created_message,
            "Le rejeu après suppression ne retourne pas la réponse initiale.",
        )
        edit_deleted_message = request(
            "PATCH",
            f"/messages/{message_id}",
            "/messages/{message_id}",
            uid=MEMBER_UID,
            body={"content": "Ne doit pas être enregistré"},
            expected_status=404,
        )
        check(
            edit_deleted_message["error"]["code"] == "not_found",
            "Un message supprimé peut encore être modifié.",
        )

        concurrent_key = f"concurrent-message-{uuid4()}"
        concurrent_content = "Message envoyé simultanément"

        def send_concurrently():
            return request(
                "POST",
                f"/channels/{channel_id}/messages",
                "/channels/{channel_id}/messages",
                uid=MEMBER_UID,
                body={"content": concurrent_content},
                extra_headers={"Idempotency-Key": concurrent_key},
                expected_status={200, 201},
                include_status=True,
            )

        with ThreadPoolExecutor(max_workers=2) as executor:
            concurrent_results = list(executor.map(lambda _: send_concurrently(), range(2)))
        concurrent_messages = [item[0] for item in concurrent_results]
        concurrent_statuses = {item[1] for item in concurrent_results}
        check(
            concurrent_statuses == {200, 201},
            "Les requêtes concurrentes ne distinguent pas création et rejeu.",
        )
        check(
            concurrent_messages[0] == concurrent_messages[1],
            "Les requêtes concurrentes ne retournent pas le même message.",
        )
        concurrent_message_id = concurrent_messages[0]["id"]
        await database_check(
            pool,
            """
            SELECT count(*) = 1 AND count(DISTINCT m.id) = 1
            FROM messages m
            JOIN idempotency_keys k ON k.message_id = m.id
            WHERE k.user_id = $1::uuid AND k.key = $2
              AND m.content = $3
            """,
            member_id,
            concurrent_key,
            concurrent_content,
            label="une seule écriture pour deux requêtes concurrentes",
        )
        check(
            await entity_event_count(
                redis_client, "message.created", concurrent_message_id
            )
            == 1,
            "L'envoi concurrent publie plusieurs événements message.created.",
        )

        request(
            "POST",
            f"/servers/{server_id}/leave",
            "/servers/{server_id}/leave",
            uid=OUTSIDER_UID,
            expected_status=404,
        )
        request(
            "POST",
            f"/servers/{server_id}/leave",
            "/servers/{server_id}/leave",
            uid=OWNER_UID,
            expected_status=400,
        )
        request(
            "POST",
            f"/servers/{server_id}/leave",
            "/servers/{server_id}/leave",
            uid=MEMBER_UID,
            expected_status=204,
        )
        await database_check(
            pool,
            """
            SELECT NOT EXISTS (
                SELECT 1 FROM server_members WHERE server_id = $1 AND user_id = $2::uuid
            )
            """,
            server_id,
            member_id,
            label="le membre qui quitte est retiré de server_members",
        )
        check(
            await member_left_event_count(redis_client, server_id, member_id) == 2,
            "member.left n'est pas publié sur les deux salons.",
        )
        request(
            "GET",
            f"/internal/channels/{channel_id}/access",
            "/internal/channels/{channel_id}/access",
            uid=MEMBER_UID,
            expected_status=404,
        )

        left_server_ids = request(
            "GET",
            "/internal/users/me/servers",
            "/internal/users/me/servers",
            uid=MEMBER_UID,
        )
        check(
            server_id not in left_server_ids["server_ids"],
            "Un membre qui a quitté le serveur est encore listé dans ses serveurs.",
        )

        openapi = request("GET", "/openapi.json", "/openapi.json")
        declared = {
            (method.upper(), path)
            for path, path_item in openapi["paths"].items()
            for method in path_item
            if method.upper() in {"GET", "POST", "PATCH", "PUT", "DELETE"}
        }
        missing = declared - tested_operations
        check(
            not missing,
            "Opérations OpenAPI non testées: "
            + ", ".join(f"{method} {path}" for method, path in sorted(missing)),
        )
        print(f"OK: {len(tested_operations)} opérations Core couvertes.")
        print("OK: API, règles d'accès, idempotence et écritures PostgreSQL vérifiées.")
        succeeded = True
        if KEEP_TEST_DATA:
            print(f"Données conservées avec le préfixe: {RUN_ID}")
            print(f"Commande de vérification: firebase_uid LIKE '{RUN_ID}-%'")
    finally:
        if not (succeeded and KEEP_TEST_DATA):
            await cleanup(pool)
        elif KEEP_TEST_DATA:
            print("Nettoyage désactivé par KEEP_TEST_DATA.")
        await pool.close()
        await redis_client.aclose()


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except Exception as error:
        print(f"ERREUR: {error}", file=sys.stderr)
        raise
