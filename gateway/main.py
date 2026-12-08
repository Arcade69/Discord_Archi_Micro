import os
import httpx
from fastapi import FastAPI, Request, Response

CORE_URL = os.getenv("CORE_URL", "http://core:8000")

app = FastAPI(title="Gateway")
client = httpx.AsyncClient(base_url=CORE_URL, timeout=10.0)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request):
    """Transmet la requête telle quelle à Core et renvoie sa réponse."""
    headers = {k: v for k, v in request.headers.items() if k.lower() != "host"}
    try:
        resp = await client.request(
            request.method, f"/{path}",
            params=request.query_params,
            headers=headers,
            content=await request.body(),
        )
    except httpx.RequestError:
        return Response(status_code=502, content=b'{"error":{"code":"CORE_UNAVAILABLE"}}',
                        media_type="application/json")
    return Response(content=resp.content, status_code=resp.status_code,
                    headers={k: v for k, v in resp.headers.items()
                             if k.lower() not in ("content-length", "transfer-encoding", "connection")})