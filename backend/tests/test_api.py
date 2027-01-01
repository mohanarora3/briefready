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


def test_unclear_points_carry_a_question():
    """Every unclear point says what to ask, and vague wording feeds the client list."""
    body = post(CLIENT_TEXT)
    assert body["unclear"]
    assert all(u["question"].endswith("?") for u in body["unclear"])
    assert any(u["question"] in body["questions"] for u in body["unclear"])


def test_questions_cover_every_missing_item():
    body = post(CLIENT_TEXT)
    assert len(body["questions"]) >= len(body["missing"])
    for item in body["missing"]:
        assert item["question"] in body["questions"]


def test_new_checklist_gaps_reach_the_api():
    body = post(CLIENT_TEXT)
    items = [m["item"] for m in body["missing"]]
    for expected in ["hosting and domain", "accessibility", "analytics", "who signs off"]:
        assert expected in items


def test_every_confirmed_point_points_at_its_own_sentence():
    """The interface highlights these spans, so each one must slice the real quote."""
    body = post(CLIENT_TEXT)
    for point in body["confirmed"]:
        start, end = point["span"]
        assert 0 <= start < end <= len(CLIENT_TEXT)
        assert CLIENT_TEXT[start:end].strip() == point["quote"].strip()


def test_rejected_claims_are_reported_with_a_reason():
    body = post(CLIENT_TEXT)
    assert body["rejected"]
    for claim in body["rejected"]:
        assert claim["point"]
        assert claim["reason"]
    assert any("word for word" in c["reason"].lower() for c in body["rejected"])
    assert len(body["rejected"]) == body["meta"]["claims_rejected"]


def test_unclear_points_say_which_kind_they_are():
    body = post(CLIENT_TEXT)
    kinds = {point["kind"] for point in body["unclear"]}
    assert kinds == {"gate", "vague"}


def test_vague_wording_points_at_the_sentence_it_came_from():
    body = post(CLIENT_TEXT)
    vague = [point for point in body["unclear"] if point["kind"] == "vague"]
    assert vague
    for point in vague:
        start, end = point["span"]
        assert CLIENT_TEXT[start:end].strip() == point["point"].strip()


def test_a_rejected_claim_never_carries_a_span():
    """A claim the gate refused cannot be highlighted: its quote is not in the text."""
    body = post(CLIENT_TEXT)
    for point in body["unclear"]:
        if point["kind"] == "gate":
            assert point["span"] is None
