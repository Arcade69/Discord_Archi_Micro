"""Sondes de santé et arrêt propre (US-32).

Ce fichier est identique dans core, gateway et realtime : chaque service est
construit et déployé seul, donc pas de bibliothèque partagée, mais le même code.

- GET /health : liveness. « Le processus répond. » Toujours 200, aucune dépendance
  testée : si elle échoue, l'orchestrateur redémarre le conteneur.
- GET /ready : readiness. « Je peux traiter du trafic. » 200 seulement si chaque
  dépendance répond en moins de CHECK_TIMEOUT, sinon 503 avec la vérification en
  échec : l'orchestrateur arrête d'envoyer du trafic, sans redémarrer.
- Pendant l'arrêt (SIGTERM reçu), /ready répond 503 pour sortir de la rotation.
"""

import asyncio
import logging
import signal
from collections.abc import Awaitable, Callable

from fastapi import APIRouter
from fastapi.responses import JSONResponse

logger = logging.getLogger("health")

CHECK_TIMEOUT = 1.0  # secondes accordées à chaque dépendance

Check = Callable[[], Awaitable[object]]


class _State:
    shutting_down = False


state = _State()


def build_router(checks: dict[str, Check]) -> APIRouter:
    """Routes /health et /ready ; `checks` associe un nom à une vérification asynchrone."""
    router = APIRouter(tags=["health"])

    async def live():
        return {"status": "ok"}

    async def ready():
        if state.shutting_down:
            return JSONResponse({"status": "shutting_down"}, status_code=503)
        names = list(checks)
        results = await asyncio.gather(
            *(asyncio.wait_for(checks[name](), CHECK_TIMEOUT) for name in names),
            return_exceptions=True,
        )
        # Seul le nom de la dépendance est exposé, jamais le détail de l'erreur.
        report = {name: "error" if isinstance(r, BaseException) else "ok" for name, r in zip(names, results)}
        if "error" in report.values():
            logger.warning("readiness en échec : %s", report)
            return JSONResponse({"status": "unavailable", "checks": report}, status_code=503)
        return {"status": "ok", "checks": report}

    router.add_api_route("/health", live, methods=["GET"])
    router.add_api_route("/ready", ready, methods=["GET"])
    # Anciennes routes, gardées pour ne rien casser (scripts, healthchecks).
    router.add_api_route("/health/live", live, methods=["GET"], include_in_schema=False)
    router.add_api_route("/health/ready", ready, methods=["GET"], include_in_schema=False)
    return router


def install_sigterm_hook(on_sigterm: Callable[[], Awaitable[None]] | None = None) -> None:
    """À appeler au démarrage (lifespan), quand uvicorn a déjà installé son gestionnaire.

    À la réception de SIGTERM (docker stop), on marque le service « en arrêt » tout de
    suite (/ready passe à 503), on lance `on_sigterm` s'il y en a un, puis on laisse
    uvicorn faire son arrêt propre : il n'accepte plus de connexions, termine les
    requêtes en cours (au plus --timeout-graceful-shutdown secondes), puis exécute la
    fin du lifespan où l'on ferme les connexions à la base et à Redis.
    """
    loop = asyncio.get_running_loop()
    previous = signal.getsignal(signal.SIGTERM)

    def handler(signum, frame):
        if not state.shutting_down:
            state.shutting_down = True
            logger.info("SIGTERM reçu : arrêt propre en cours")
            if on_sigterm is not None:
                loop.call_soon_threadsafe(lambda: loop.create_task(on_sigterm()))
        if callable(previous):
            previous(signum, frame)
        else:
            signal.signal(signal.SIGTERM, previous)
            signal.raise_signal(signal.SIGTERM)

    signal.signal(signal.SIGTERM, handler)
