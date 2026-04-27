import psycopg2
import redis as redis_lib
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from restauro_api.config import Settings, get_settings
from restauro_api.odoo_client import OdooClient

router = APIRouter()


@router.get("/health", tags=["ops"])
def health(settings: Settings = Depends(get_settings)) -> JSONResponse:
    """
    Liveness check. Returns 200 if all dependencies are reachable,
    503 with details if any are down.
    """
    result: dict[str, str] = {}
    healthy = True

    # PostgreSQL
    try:
        conn = psycopg2.connect(settings.database_url, connect_timeout=3)
        conn.close()
        result["postgres"] = "ok"
    except Exception as exc:
        result["postgres"] = f"error: {exc}"
        healthy = False

    # Redis
    try:
        r = redis_lib.from_url(settings.redis_url, socket_connect_timeout=3)
        r.ping()
        result["redis"] = "ok"
    except Exception as exc:
        result["redis"] = f"error: {exc}"
        healthy = False

    # Odoo
    try:
        if OdooClient(settings).ping():
            result["odoo"] = "ok"
        else:
            result["odoo"] = "error: ping returned false"
            healthy = False
    except Exception as exc:
        result["odoo"] = f"error: {exc}"
        healthy = False

    return JSONResponse(
        content=result,
        status_code=200 if healthy else 503,
    )
