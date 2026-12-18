"""The isolated example must stay independent of the order and Telegram demos."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.support_api import create_app

ROOT = Path(__file__).resolve().parents[1]
ROUTE = "/api/support"
client = TestClient(create_app())


def test_only_support_and_its_schema_are_exposed():
    assert set(client.get("/openapi.json").json()["paths"]) == {ROUTE}
    assert client.get(ROUTE).status_code == 405
    for url in ("/", "/support/", "/docs", "/redoc", "/api/catalog", "/tma", "/health"):
        assert client.get(url).status_code == 404
    for url in ("/api/orders", "/webhooks/payment", "/api/ask"):
        assert client.post(url, json={}).status_code == 404


def test_handbook_cases_use_the_same_results_over_http():
    cases = json.loads((ROOT / "tests" / "acceptance.json").read_text(encoding="utf-8"))
    for row in cases:
        query = {"question": row["question"], "lang": row["lang"]}
        response = client.post(ROUTE, json=query)
        assert response.status_code == 200
        data = response.json()
        assert "question" not in data and data["lang"] == row["lang"]
        if row["expected"] == "operator":
            assert data["route"] == "operator" and "reason" in data
            assert not {"source", "answer", "similarity"} & data.keys()
        else:
            assert data["route"] == "answer"
            assert data["source"]["id"] == row["expected"]
            assert data["answer"] and 0 <= data["similarity"] <= 1


@pytest.mark.parametrize(
    "body",
    [
        {"question": " "},
        {"question": "valid question", "lang": "private-fixture"},
        {"question": "hello", "private-fixture": "extra"},
        {"question": ["private-fixture"]},
        {"question": "private-fixture" * 36},
    ],
)
def test_bad_input_never_echoes_a_value_or_field(body):
    response = client.post(ROUTE, json=body)
    assert response.status_code == 422
    assert "private-fixture" not in response.text
    assert set(response.json()) == {"detail"}


def test_malformed_json_does_not_echo_input():
    response = client.post(
        ROUTE, content=b'{"question":"private-fixture"', headers={"content-type": "application/json"}
    )
    assert response.status_code == 422
    assert "private-fixture" not in response.text


def test_unreadable_body_is_rejected_without_reflecting_input():
    response = client.post(ROUTE, content=b"\xff\xfaprivate-fixture", headers={"content-type": "application/json"})
    assert response.status_code == 400
    assert "private-fixture" not in response.text


def test_size_boundary_uses_bytes_before_json_parsing():
    payload = json.dumps({"question": "Сколько стоит доставка?"}, ensure_ascii=False).encode()
    full = payload.ljust(8192)
    headers = {"content-type": "application/json"}
    assert client.post(ROUTE, content=full, headers=headers).status_code == 200
    assert client.post(ROUTE, content=full + b" ", headers=headers).status_code == 413
    parts = iter([full[:4000], full[4000:], b" "])
    assert client.post(ROUTE, content=parts, headers=headers).status_code == 413


def test_published_examples_replay_against_the_standalone_api():
    checked_in = json.loads((ROOT / "examples" / "support.openapi.json").read_text(encoding="utf-8"))
    live = client.get("/openapi.json").json()
    for spec in (checked_in, live):
        assert spec["openapi"].startswith("3.1.")
        operation = spec["paths"][ROUTE]["post"]
        requests = operation["requestBody"]["content"]["application/json"]["examples"]
        assert set(requests) == {"return", "damaged", "unknown", "twoTopics", "tooShort"}
        for name, request in requests.items():
            response = client.post(ROUTE, json=request["value"])
            assert response.status_code == (422 if name == "tooShort" else 200)
            result = operation["responses"][str(response.status_code)]
            expected = result["content"]["application/json"]["examples"][name]["value"]
            assert response.json() == expected
