import hashlib
import hmac
import json
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request

from app import config
from app.database import get_session_factory
from app.models import WebhookEvent


router = APIRouter(prefix="/webhooks", tags=["webhooks"])
logger = logging.getLogger("uvicorn.error")


def is_valid_signature(body: bytes, signature: str) -> bool:
    expected = hmac.new(config.WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    received = signature.removeprefix("sha256=")
    return hmac.compare_digest(expected.encode(), received.encode())


def process_event(body: bytes, session_factory) -> None:
    text = body.decode("utf-8", errors="replace")
    try:
        data = json.loads(text)
        event_type = str(data.get("type", "unknown"))[:100]
    except (ValueError, AttributeError):    # not JSON, or not a JSON object
        event_type = "invalid"
    try:
        with session_factory() as db:
            db.add(WebhookEvent(event_type=event_type, payload=text))
            db.commit()
        logger.info("Webhook event saved: %r", event_type)
    except Exception:
        logger.exception("Could not save webhook event")


@router.post("/customer-events")
async def customer_events(
    request: Request,
    background_tasks: BackgroundTasks,
    x_signature: str | None = Header(default=None),
    session_factory=Depends(get_session_factory),
):
    if not config.WEBHOOK_SECRET:
        raise HTTPException(500, "WEBHOOK_SECRET is not configured")
    body = await request.body()     # raw bytes, exactly as signed
    if x_signature is None or not is_valid_signature(body, x_signature):
        raise HTTPException(401, "Invalid signature")
    background_tasks.add_task(process_event, body, session_factory)
    return {"status": "accepted"}
