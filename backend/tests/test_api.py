"""End-to-end tests over the review endpoint."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

CLIENT_TEXT = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)


def post(text: str) -> dict:
    response = client.post("/api/review", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def test_health():
    assert client.get("/api/health").json()["status"] == "ok"


def test_three_groups_are_returned():
    body = post(CLIENT_TEXT)
    assert body["confirmed"]
    assert body["unclear"]
    assert body["missing"]
    assert body["questions"]
    assert body["brief_sections"]


def test_every_confirmed_point_carries_a_quote_from_the_text():
    body = post(CLIENT_TEXT)
    for point in body["confirmed"]:
        assert point["quote"]
        assert point["quote"] in CLIENT_TEXT


def test_paraphrased_candidate_from_the_extractor_is_not_confirmed():
    """The stub extractor always proposes one paraphrase; it must be downgraded."""
    body = post(CLIENT_TEXT)
    confirmed_points = " ".join(p["point"] for p in body["confirmed"]).lower()
    assert "modern, professional design" not in confirmed_points
    assert body["meta"]["claims_rejected"] >= 1
    reasons = " ".join(u["reason"] for u in body["unclear"]).lower()
    assert "word for word" in reasons


def test_claims_from_outside_the_text_never_reach_confirmed():
    body = post("Please build me something nice for my shop.")
    for point in body["confirmed"]:
        assert point["quote"] in "Please build me something nice for my shop."


def test_empty_text_is_refused():
    assert client.post("/api/review", json={"text": ""}).status_code == 422
