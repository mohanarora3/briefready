"""End-to-end tests for the roadmap features over the API."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

BAKERY = (
    "Hi, we need a website for our bakery. It should have five pages, one of them "
    "a gallery. We want it live before Diwali. We will send the photos ourselves. "
    "Make it look modern and professional."
)


def review(text: str = BAKERY) -> dict:
    response = client.post("/api/review", json={"text": text})
    assert response.status_code == 200, response.text
    return response.json()


def test_review_still_returns_the_original_fields():
    body = review()
    for key in (
        "confirmed", "unclear", "missing", "rejected", "brief_title",
        "brief_sections", "deliverables", "questions", "meta",
    ):
        assert key in body


def test_every_question_carries_a_priority_a_reason_and_a_worth():
    body = review()
    assert body["question_details"]
    for question in body["question_details"]:
        assert question["priority"] in {"critical", "important", "optional"}
        assert question["why"]
        assert question["question"].endswith("?")
        assert question["gain"] >= 0
    assert [q["question"] for q in body["question_details"]] == body["questions"]


def test_the_question_list_is_sorted_by_priority():
    body = review()
    order = {"critical": 0, "important": 1, "optional": 2}
    ranks = [order[q["priority"]] for q in body["question_details"]]
    assert ranks == sorted(ranks)


def test_the_readiness_report_explains_itself():
    body = review()
    report = body["readiness"]
    assert 0 <= report["score"] <= 100
    assert report["band"]
    assert sum(line["weight"] for line in report["rubric"]) == 100
    assert report["next_steps"]
    assert "not a prediction of success" in report["disclaimer"]


def test_every_confirmed_requirement_has_proposed_acceptance_criteria():
    body = review()
    assert len(body["acceptance"]) == len(body["confirmed"])
    for group in body["acceptance"]:
        assert group["status"] == "proposed"
        assert group["criteria"]
        assert group["quote"] in BAKERY


def test_the_trace_covers_every_brief_item_and_points_at_its_source():
    body = review()
    kinds = {item["kind"] for item in body["trace"]}
    assert kinds == {"requirement", "gap"}
    assert len(body["trace"]) == len(body["confirmed"]) + len(body["missing"])
    for item in body["trace"]:
        if item["kind"] == "requirement":
            assert item["status"] == "confirmed"
            assert item["quote"] in BAKERY
            assert item["span"] is not None
        else:
            assert item["status"] == "unresolved"
            assert item["quote"] == ""
            assert item["question"].endswith("?")


def test_health_reports_which_extractor_is_running():
    assert client.get("/api/health").json()["extractor"] == "stub"


def test_scope_endpoint_compares_a_later_request():
    response = client.post(
        "/api/scope",
        json={
            "original": BAKERY,
            "request": "It should have five pages, one of them a gallery. Also build an admin dashboard.",
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["counts"]["already_agreed"] >= 1
    assert body["counts"]["new"] >= 1
    assert body["counts"]["needs_approval"] == body["counts"]["changed"] + body["counts"]["new"]
    assert body["rule"]


def test_answers_endpoint_regenerates_the_brief():
    response = client.post(
        "/api/answers",
        json={"text": BAKERY, "answers": "Budget is 60000 rupees. Hosting is on Vercel."},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert {item["decision"] for item in body["resolutions"]} >= {"budget", "hosting and domain"}
    assert body["brief_sections"]
    assert body["readiness"]["score"] > 0
    assert body["meta"]["quote_rule"]


def test_empty_input_is_still_refused():
    assert client.post("/api/scope", json={"original": "", "request": "x"}).status_code == 422
    assert client.post("/api/answers", json={"text": BAKERY, "answers": ""}).status_code == 422
