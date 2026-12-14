import json
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from scripts.evaluate import CASES, evaluate
from src.app import app
from src.rag_engine import KnowledgeBaseRAG, chunk_text
from src.support import DOCS, SupportDesk, sample_rows

desk = SupportDesk()
client = TestClient(app)


@pytest.mark.parametrize("size,overlap", [(0, 0), (1, 1), (12, 14), (12, -1)])
def test_bad_chunk_configuration(size, overlap):
    with pytest.raises(ValueError):
        chunk_text("text", max_chars=size, overlap=overlap)


def test_overlapping_chunks_always_advance():
    text = "One. Two. Three. Four. Five. Six."
    chunks = chunk_text(text, max_chars=9, overlap=8)
    assert len(chunks) <= len(text)
    assert all(0 < len(chunk) <= 9 for chunk in chunks)
    assert chunks[-1].endswith("Six.")
    assert chunk_text("  \n ") == []
    with pytest.raises(ValueError):
        KnowledgeBaseRAG().search("question", top_k=0)


def test_acceptance_examples_are_separate_and_reproducible():
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    samples = {question.lower() for _, question in sample_rows(desk.book)}
    assert len(cases) == len({case["question"] for case in cases})
    assert not {row["question"].lower() for row in cases} & samples
    assert evaluate() == {"answered": 56, "escalated": 40}


def test_examples_return_exact_passages_in_either_language():
    for key, example in sample_rows(desk.book):
        for lang in ("ru", "en"):
            result = desk.resolve(example, lang)
            assert result["source"]["id"] == key
            assert result["answer"] == desk.articles[key][lang]["answer"]
            assert 0 < result["similarity"] <= 1


def test_index_covers_handbook():
    weights = json.loads((DOCS / "weights.json").read_text(encoding="utf-8"))
    assert weights["examples"] == len(list(sample_rows(desk.book)))
    assert desk.articles.keys() == desk.book["matches"].keys()
    assert len(set(a["section"] for a in desk.articles.values())) == len(desk.articles)


@pytest.mark.parametrize("question", ["Привет!", "Куда сходить в выходные?", "Нужен оператор", "Чек 203040"])
def test_operator_has_no_suggested_answer_or_personal_data(question):
    payload = client.post("/api/support", json={"question": question}).json()
    assert payload["route"] == "operator"
    assert not {"question", "answer", "source", "similarity"} & payload.keys()


@pytest.mark.parametrize("body", [
    {"question": "   "}, {"question": "ab", "lang": "fr"}, {"question": "a" * 501},
    {"question": "valid question", "id": 42},
])
def test_bad_input(body):
    assert client.post("/api/support", json=body).status_code == 422


def test_endpoint_is_bilingual():
    body = client.post("/api/support", json={"question": "Как вернуть товар?", "lang": "en"}).json()
    assert body["source"]["title"] == "Return an item"
    assert body["answer"] == desk.articles["returns"]["en"]["answer"]


def test_demo_webhook_is_disabled_without_configuration(monkeypatch):
    monkeypatch.delenv("PAYMENT_WEBHOOK_SECRET", raising=False)
    assert client.post("/webhooks/payment", json={}).status_code == 503


def test_bot_formats_source_and_never_promises_a_message():
    import asyncio

    from src.bot import on_question, reply
    assert "§ 03.1" in reply("Как вернуть товар?")
    assert "§ 01.2" in reply("How much is delivery?")
    assert "никому" in reply("Номер посылки 22112233")
    assert "one question" in reply("Where is my receipt and how do I return my order?")
    assert "500" in reply("а" * 501)
    assert "personal" in reply("/start")
    message = AsyncMock()
    message.text = "От какой суммы доставка бесплатная?"
    asyncio.run(on_question(message))
    message.answer.assert_awaited_once_with(reply(message.text))
