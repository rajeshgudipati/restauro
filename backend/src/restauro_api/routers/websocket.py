"""
WebSocket — Build 6.

WS /ws/{restaurant_id}?token=<JWT>

Redis pub/sub channels:
  restauro:{restaurant_id}:orders
  restauro:{restaurant_id}:tables
  restauro:{restaurant_id}:alerts
"""

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect
from jose import JWTError

from restauro_api import auth as auth_lib
from restauro_api.config import Settings, get_settings

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/{restaurant_id}")
async def websocket_endpoint(
    websocket: WebSocket,
    restaurant_id: int,
    token: str = Query(..., description="JWT access token"),
    settings: Settings = Depends(get_settings),
):
    try:
        auth_lib.decode_token(token, settings)
    except (JWTError, Exception):  # noqa: BLE001
        await websocket.close(code=1008)
        return

    await websocket.accept()
    await websocket.send_json(
        {"type": "connected", "restaurant_id": restaurant_id}
    )

    try:
        import redis.asyncio as aioredis  # noqa: PLC0415

        redis_client = aioredis.from_url(settings.redis_url)
        pubsub = redis_client.pubsub()
        pattern = f"restauro:{restaurant_id}:*"
        await pubsub.psubscribe(pattern)

        async for message in pubsub.listen():
            if message["type"] == "pmessage":
                raw = message["data"]
                text = raw if isinstance(raw, str) else raw.decode()
                await websocket.send_text(text)
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        pass
    finally:
        try:
            await pubsub.punsubscribe(pattern)
            await redis_client.aclose()
        except Exception:  # noqa: BLE001
            pass
