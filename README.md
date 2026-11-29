# AI / RAG Support Assistant & Telegram Mini App (Reference Implementation)

![Tests](https://img.shields.io/badge/pytest-3_passed-2ea44f?style=flat-square&logo=pytest&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Telegram Mini App](https://img.shields.io/badge/Telegram_Mini_App-26A5E4?style=flat-square&logo=telegram&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_%2B_Nginx_SSL-2496ED?style=flat-square&logo=docker&logoColor=white)

Clean, production-structured reference architecture combining:
1. **Grounded RAG Knowledge-Base Engine (`src/rag_engine.py`):** Document chunking, TF-IDF cosine retrieval, anti-hallucination prompt builder, and automatic human-operator escalation when no match is found.
2. **Telegram Mini App Storefront (`web/index.html` + `/tma`):** Mobile-first Telegram WebApp UI using native `tg-theme-*` CSS variables and official **`initData` HMAC-SHA256** verification (`src/security.py`).
3. **Signed Payment Webhooks (`/webhooks/payment`):** Constant-time HMAC-SHA256 verification pattern ready for YooKassa, SBP, or Crypto payment gateways.
4. **DevOps Pack (`Dockerfile`, `docker-compose.yml`, `deploy/nginx.conf.example`):** Turnkey HTTPS reverse proxy and container setup for Linux VPS.

## Architecture

```mermaid
flowchart LR
    U["Telegram User / Mini App"] -->|"initData HMAC"| API["FastAPI Backend"]
    API --> RAG["RAG Retriever (Chunking + Cosine Search)"]
    API --> ORD["Order Store"]
    PAY["YooKassa / SBP / Crypto Gateway"] -->|"HMAC-SHA256 Webhook"| API
```

## Run Locally & Test

```bash
pip install -r requirements.txt pytest
pytest -v
uvicorn src.app:app --reload
# Open http://127.0.0.1:8000/tma or http://127.0.0.1:8000/docs
```
