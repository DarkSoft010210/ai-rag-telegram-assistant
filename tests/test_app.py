from __future__ import annotations

import hashlib
import hmac
import json
from urllib.parse import urlencode

from fastapi.testclient import TestClient

from src.app import app
from src.security import verify_telegram_init_data

client = TestClient(app)


def _sign_init_data(fields: dict[str, str], bot_token: str) -> str:
    check_str = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    digest = hmac.new(secret, check_str.encode(), hashlib.sha256).hexdigest()
    return urlencode({**fields, "hash": digest})


def test_rag_grounding_and_escalation() -> None:
    r_hit = client.post("/api/ask", json={"question": "How long do Telegram bots with payments take?"})
    assert r_hit.status_code == 200
    body = r_hit.json()
    assert body["grounded"] is True
    assert body["escalate_to_human"] is False
    assert body["sources"][0]["doc_id"] == "pricing"

    r_miss = client.post("/api/ask", json={"question": "Quantum astrophysics dark matter equation"})
    assert r_miss.status_code == 200
    assert r_miss.json()["escalate_to_human"] is True


def test_telegram_init_data_hmac() -> None:
    token = "123456:TEST_BOT_TOKEN"
    signed = _sign_init_data({"auth_date": "1760000000", "user": json.dumps({"id": 42, "first_name": "Alex"})}, token)
    verified = verify_telegram_init_data(signed, token)
    assert verified is not None
    assert verified["user"]["id"] == 42
    assert verify_telegram_init_data(signed + "tamper", token) is None


def test_order_and_signed_payment_webhook(monkeypatch) -> None:
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", "demo_secret")
    order = client.post("/api/orders", json={"item_id": "bot-std", "contact": "@client_demo"}).json()
    order_id = order["order_id"]
    payload = json.dumps({"order_id": order_id, "status": "paid"}).encode("utf-8")
    sig = hmac.new(b"demo_secret", payload, hashlib.sha256).hexdigest()

    bad = client.post("/webhooks/payment", content=payload, headers={"X-Webhook-Signature": "deadbeef"})
    assert bad.status_code == 403

    good = client.post("/webhooks/payment", content=payload, headers={"X-Webhook-Signature": sig})
    assert good.status_code == 200
    assert good.json()["status"] == "paid"
