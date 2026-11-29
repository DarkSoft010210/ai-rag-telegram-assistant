"""FastAPI backend for AI/RAG support assistant, Telegram Mini App storefront, and payment webhooks."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from src.rag_engine import KnowledgeBaseRAG
from src.security import verify_telegram_init_data, verify_webhook_signature

app = FastAPI(title="AI RAG Assistant & Telegram Mini App API", version="1.0.0")

kb = KnowledgeBaseRAG()
kb.add_document(
    "pricing",
    "Services & Turnaround",
    "Telegram bots with payments take 2 to 5 business days. "
    "AI RAG assistants connect to PDF, Notion, and Google Sheets knowledge bases. "
    "Linux VPS deployment includes Docker, Nginx reverse proxy, and automated SSL certificates.",
)
kb.add_document(
    "payments",
    "Billing & Legal",
    "Domestic RU payments support MIR/SBP with official Self-Employed (NPD) receipts. "
    "International payouts support USDT/USDC/ETH/BNB or official invoicing via Solar Staff.",
)

CATALOG: list[dict[str, Any]] = [
    {"id": "bot-std", "name": "Telegram Bot + Payments", "price_usd": 120, "days": "3-5d"},
    {"id": "tma-mvp", "name": "Telegram Mini App (TMA)", "price_usd": 250, "days": "5-10d"},
    {"id": "rag-bot", "name": "AI / RAG Knowledge Bot", "price_usd": 200, "days": "4-7d"},
    {"id": "vps-ops", "name": "VPS + Docker + SSL Setup", "price_usd": 60, "days": "1-2d"},
]

ORDERS: dict[str, dict[str, Any]] = {}


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=2, ge=1, le=5)


class OrderRequest(BaseModel):
    item_id: str
    contact: str = Field(min_length=2, max_length=120)
    init_data: str | None = None


@app.get("/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "indexed_chunks": kb.chunk_count, "catalog_items": len(CATALOG)}


@app.get("/api/catalog")
def get_catalog() -> dict[str, Any]:
    return {"items": CATALOG}


@app.post("/api/ask")
def ask_rag(req: AskRequest) -> dict[str, Any]:
    prompt, hits = kb.build_grounded_prompt(req.question, top_k=req.top_k)
    return {
        "grounded": bool(hits),
        "escalate_to_human": not bool(hits),
        "sources": [{"doc_id": h.chunk.doc_id, "title": h.chunk.title, "score": h.score} for h in hits],
        "context_preview": hits[0].chunk.text if hits else "",
        "prompt_ready": prompt,
    }


@app.post("/api/orders")
def create_order(req: OrderRequest) -> dict[str, Any]:
    item = next((x for x in CATALOG if x["id"] == req.item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Catalog item not found")

    tg_user = None
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    if req.init_data and bot_token:
        parsed = verify_telegram_init_data(req.init_data, bot_token)
        if not parsed:
            raise HTTPException(status_code=401, detail="Invalid Telegram initData signature")
        tg_user = parsed.get("user")

    order_id = f"ORD-{len(ORDERS) + 1001}"
    ORDERS[order_id] = {
        "order_id": order_id,
        "item_id": item["id"],
        "price_usd": item["price_usd"],
        "contact": req.contact,
        "tg_user": tg_user,
        "status": "pending_payment",
    }
    return ORDERS[order_id]


@app.post("/webhooks/payment")
async def payment_webhook(
    request: Request,
    x_webhook_signature: str = Header(default=""),
) -> dict[str, Any]:
    raw_body = await request.body()
    secret = os.getenv("PAYMENT_WEBHOOK_SECRET", "demo_secret")
    if not verify_webhook_signature(raw_body, x_webhook_signature, secret):
        raise HTTPException(status_code=403, detail="Invalid webhook signature")

    payload = await request.json()
    order_id = str(payload.get("order_id", ""))
    if order_id not in ORDERS:
        raise HTTPException(status_code=404, detail="Order not found")

    ORDERS[order_id]["status"] = str(payload.get("status", "paid"))
    return {"ok": True, "order_id": order_id, "status": ORDERS[order_id]["status"]}


@app.get("/tma", response_class=HTMLResponse)
def telegram_mini_app() -> str:
    html_path = Path(__file__).resolve().parent.parent / "web" / "index.html"
    return html_path.read_text(encoding="utf-8")
