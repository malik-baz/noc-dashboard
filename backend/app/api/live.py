"""Authenticated SSE invalidation with snapshot recovery on every connection."""

import asyncio
import json
import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from redis.exceptions import RedisError

from app.auth.service import current_user
from app.services.live import CHANNEL

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1", tags=["Live updates"])


def frame(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"


def session_active(request: Request, token: str) -> bool:
    """Authenticate in a short-lived session, including on heartbeat checks."""
    with request.app.state.session_factory() as session:
        try:
            current_user(session, noc_session=token)
            return True
        except HTTPException:
            return False


@router.get("/live", response_class=StreamingResponse)
async def live(request: Request):
    token = request.cookies.get("noc_session")
    if not token or not await asyncio.to_thread(session_active, request, token):
        raise HTTPException(401, "Sign in to continue")
    pubsub = request.app.state.async_redis.pubsub()
    try:
        # Subscribe before the snapshot. Changes during the initial fetch remain queued.
        await pubsub.subscribe(CHANNEL)
    except (RedisError, OSError):
        await pubsub.aclose()
        raise HTTPException(503, "Live updates temporarily unavailable") from None

    async def events():
        try:
            yield "retry: 2000\n\n"
            yield frame("snapshot", {})
            last_check = asyncio.get_running_loop().time()
            while not await request.is_disconnected():
                message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1)
                if message and message.get("type") == "message":
                    try:
                        value = json.loads(message["data"])
                    except (TypeError, ValueError):
                        continue
                    if isinstance(value, dict) and value.get("kind") in {"tick", "alarm"}:
                        yield frame("change", {"kind": value["kind"]})
                now = asyncio.get_running_loop().time()
                if now - last_check >= 15:
                    if not await asyncio.to_thread(session_active, request, token):
                        yield frame("auth_expired", {})
                        break
                    yield frame("heartbeat", {})
                    last_check = now
        except (RedisError, OSError):
            logger.warning("Live subscription interrupted; browser will reconnect")
        finally:
            await pubsub.aclose()

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
