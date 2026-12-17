"""Sends a valid, a tampered and an unsigned webhook. Start the server first."""
import hashlib
import hmac
import json
import os

import requests
from dotenv import load_dotenv

load_dotenv(".env")
URL = "http://127.0.0.1:8000/webhooks/customer-events"
SECRET = os.environ["WEBHOOK_SECRET"]

body = json.dumps({"type": "customer.created", "customer_id": 1}).encode()
signature = hmac.new(SECRET.encode(), body, hashlib.sha256).hexdigest()


def send(label, payload, headers):
    resp = requests.post(URL, data=payload, timeout=10,
                         headers={"Content-Type": "application/json", **headers})
    print(f"{label} -> {resp.status_code} {resp.json()}")


send("Valid signature", body, {"X-Signature": signature})
send("Tampered payload", body.replace(b"1}", b"2}"), {"X-Signature": signature})
send("Missing signature", body, {})
