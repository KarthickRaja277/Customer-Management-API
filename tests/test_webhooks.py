import hashlib
import hmac

import pytest
from sqlalchemy import select

from app import config
from app.database import get_session_factory
from app.main import app
from app.models import WebhookEvent
from app.routers import webhooks
from conftest import SECRET

URL = "/webhooks/customer-events"
BODY = b'{"type": "customer.created", "customer_id": 1}'


def sign(body: bytes) -> str:
    return hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def saved_events(session_factory):
    with session_factory() as db:
        return db.scalars(select(WebhookEvent)).all()


# Test 1: Valid signature
@pytest.mark.parametrize("prefix", ["", "sha256="])
def test_valid_signature(client, session_factory, prefix):
    resp = client.post(URL, content=BODY, headers={"X-Signature": prefix + sign(BODY)})

    assert resp.status_code == 200
    assert resp.json() == {"status": "accepted"}
    assert [e.event_type for e in saved_events(session_factory)] == ["customer.created"]


# Test 2: Tampered payload
def test_tampered_payload(client, session_factory):
    tampered = BODY.replace(b"1}", b"2}")
    resp = client.post(URL, content=tampered, headers={"X-Signature": sign(BODY)})

    assert resp.status_code == 401
    assert resp.json() == {"detail": "Invalid signature"}
    assert saved_events(session_factory) == []


# Test 3: Missing signature
def test_missing_signature(client, session_factory):
    resp = client.post(URL, content=BODY)

    assert resp.status_code == 401
    assert resp.json() == {"detail": "Invalid signature"}
    assert saved_events(session_factory) == []


# Test 4: Signed but unexpected body
@pytest.mark.parametrize("body", [b"not json", b"[1, 2]"])
def test_signed_but_unexpected_body(client, session_factory, body):
    resp = client.post(URL, content=body, headers={"X-Signature": sign(body)})

    assert resp.status_code == 200
    assert saved_events(session_factory)[0].event_type == "invalid"


# Test 5: Secret not configured
def test_secret_not_configured(client, monkeypatch):
    monkeypatch.setattr(config, "WEBHOOK_SECRET", "")

    assert client.post(URL, content=BODY).status_code == 500


# Test 6: Database save failure is logged
def test_save_failure_is_logged(client, monkeypatch):
    logged = []

    def broken():
        raise RuntimeError("database down")

    monkeypatch.setattr(webhooks.logger, "exception", logged.append)
    app.dependency_overrides[get_session_factory] = lambda: broken

    resp = client.post(URL, content=BODY, headers={"X-Signature": sign(BODY)})

    assert resp.status_code == 200
    assert "Could not save webhook event" in logged