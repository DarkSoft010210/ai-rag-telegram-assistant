"""Local FAQ application and separate reference endpoints for retrieval and signed events."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from src.rag_engine import KnowledgeBaseRAG
from src.security import verify_telegram_init_data, verify_webhook_signature
from src.support import DOCS, SupportDesk

app = FastAPI(title="Parcel support desk and RAG examples", version="2.0.0")
desk = SupportDesk()
app.mount("/support", StaticFiles(directory=DOCS, html=True), name="support")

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
    model_config = ConfigDict(str_strip_whitespace=True)
    question: str = Field(min_length=2, max_length=1000)
    top_k: int = Field(default=2, ge=1, le=5)


class SupportRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=2, max_length=500)
    lang: Literal["ru", "en"] = "ru"


class OrderRequest(BaseModel):
    item_id: str
    contact: str | None = Field(default=None, min_length=2, max_length=120)
    init_data: str | None = None


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse("/support/")


@app.post("/api/support")
def support(req: SupportRequest) -> dict[str, Any]:
    return desk.resolve(req.question, req.lang)


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "indexed_chunks": kb.chunk_count,
        "catalog_items": len(CATALOG),
        "handbook": desk.book["revision"],
        "topics": len(desk.articles),
    }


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
    if bot_token:
        parsed = verify_telegram_init_data(req.init_data or "", bot_token)
        if not parsed:
            raise HTTPException(status_code=401, detail="Invalid Telegram initData signature")
        tg_user = parsed.get("user")

    order_id = f"ORD-{uuid4().hex}"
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
    secret = os.getenv("PAYMENT_WEBHOOK_SECRET")
    if not secret:
        raise HTTPException(status_code=503, detail="Demo webhook is disabled")
    if not verify_webhook_signature(raw_body, x_webhook_signature, secret):
        raise HTTPException(status_code=403, detail="Invalid webhook signature")

    try:
        payload = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Expected JSON") from exc
    if not isinstance(payload, dict) or payload.get("status") not in ("paid", "cancelled"):
        raise HTTPException(status_code=422, detail="Expected an explicit event status")
    order_id = str(payload.get("order_id", ""))
    if order_id not in ORDERS:
        raise HTTPException(status_code=404, detail="Order not found")

    if ORDERS[order_id]["status"] not in ("pending_payment", payload["status"]):
        raise HTTPException(status_code=409, detail="Order is already closed")
    ORDERS[order_id]["status"] = payload["status"]
    return {"ok": True, "order_id": order_id, "status": ORDERS[order_id]["status"]}


@app.get("/tma", response_class=HTMLResponse)
def telegram_mini_app() -> str:
    html_path = Path(__file__).resolve().parent.parent / "web" / "index.html"
    return html_path.read_text(encoding="utf-8")
