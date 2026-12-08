import os
import httpx
import firebase_admin
from firebase_admin import auth as fb_auth
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

CORE_URL = os.getenv("CORE_URL", "http://core:8000")
FIREBASE_PROJECT_ID = os.environ["FIREBASE_PROJECT_ID"]
# Origines du front autorisées, séparées par des virgules
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",") if o.strip()]

# Pour vérifier un jeton, Firebase n'a besoin que de l'identifiant du projet.
firebase_admin.initialize_app(options={"projectId": FIREBASE_PROJECT_ID})

app = FastAPI(title="Gateway")
# Le navigateur ne parle qu'à la Gateway : c'est donc ici qu'on gère le CORS.
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
)
client = httpx.AsyncClient(base_url=CORE_URL, timeout=10.0)


def error(status: int, code: str, message: str) -> Response:
    return Response(status_code=status, media_type="application/json",
                    content=f'{{"error":{{"code":"{code}","message":"{message}"}}}}'.encode())


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request):
    # 1. Vérifier le jeton Firebase
    auth_header = request.headers.get("authorization", "")
    if not auth_header.startswith("Bearer "):
        return error(401, "UNAUTHENTICATED", "Jeton manquant")
    try:
        user = fb_auth.verify_id_token(auth_header.removeprefix("Bearer "))
    except Exception:
        return error(401, "UNAUTHENTICATED", "Jeton invalide ou expire")

    # 2. Transmettre à Core avec l'identité vérifiée
    headers = {k: v for k, v in request.headers.items()
               if k.lower() not in ("host", "authorization") and not k.lower().startswith("x-user-")}
    headers["X-User-Id"] = user["uid"]
    headers["X-User-Email"] = user.get("email", "")
    headers["X-User-Name"] = user.get("name", "")

    try:
        resp = await client.request(request.method, f"/{path}", params=request.query_params,
                                    headers=headers, content=await request.body())
    except httpx.RequestError:
        return error(502, "CORE_UNAVAILABLE", "Service indisponible")
    return Response(content=resp.content, status_code=resp.status_code,
                    headers={k: v for k, v in resp.headers.items()
                             if k.lower() not in ("content-length", "transfer-encoding", "connection")})