"""Tests for the provider-agnostic model client.

No test calls a provider: the point of these is that no key, and no network,
leaves the deterministic extractor in charge.
"""

from __future__ import annotations

import json

from app.model import _parse_claims, extract_claims, extractor_name, settings


def test_without_a_key_the_deterministic_extractor_runs(monkeypatch):
    monkeypatch.delenv("BRIEFREADY_API_KEY", raising=False)
    claims, extractor, note = extract_claims("We need five pages and a gallery.")
    assert claims is None
    assert extractor == "stub"
    assert "no model key" in note.lower()
    assert extractor_name() == "stub"


def test_gemini_is_inferred_from_its_base_url(monkeypatch):
    monkeypatch.setenv("BRIEFREADY_API_KEY", "not-a-real-key")
    monkeypatch.delenv("BRIEFREADY_PROVIDER", raising=False)
    monkeypatch.setenv("BRIEFREADY_BASE_URL", "https://generativelanguage.googleapis.com/v1beta")
    assert settings()["provider"] == "gemini"


def test_an_openai_compatible_endpoint_is_the_default(monkeypatch):
    monkeypatch.setenv("BRIEFREADY_API_KEY", "not-a-real-key")
    monkeypatch.delenv("BRIEFREADY_PROVIDER", raising=False)
    monkeypatch.delenv("BRIEFREADY_BASE_URL", raising=False)
    config = settings()
    assert config["provider"] == "openai"
    assert config["base_url"].startswith("https://")


def test_a_failing_provider_falls_back_to_the_deterministic_extractor(monkeypatch):
    """An unreachable endpoint must never break the page."""
    monkeypatch.setenv("BRIEFREADY_API_KEY", "not-a-real-key")
    monkeypatch.setenv("BRIEFREADY_PROVIDER", "openai")
    monkeypatch.setenv("BRIEFREADY_BASE_URL", "http://127.0.0.1:9")
    claims, extractor, note = extract_claims("We need five pages and a gallery.")
    assert claims is None
    assert extractor == "stub"
    assert "deterministic extractor ran" in note


def test_parses_a_json_reply_with_or_without_fences():
    payload = json.dumps({"claims": [{"point": "Five pages", "quote": "It should have five pages"}]})
    for raw in (payload, f"```json\n{payload}\n```"):
        claims = _parse_claims(raw)
        assert claims and claims[0].quote == "It should have five pages"


def test_a_reply_that_is_not_json_is_not_used():
    assert _parse_claims("I think the client wants five pages.") is None
    assert _parse_claims('{"claims": "five pages"}') is None


def test_a_claim_without_a_quote_is_dropped():
    raw = json.dumps({"claims": [{"point": "Five pages", "quote": ""}, {"point": "Gallery", "quote": "one of them a gallery"}]})
    claims = _parse_claims(raw)
    assert len(claims) == 1


def test_a_gemini_key_prefix_picks_the_gemini_api(monkeypatch):
    monkeypatch.setenv("BRIEFREADY_API_KEY", "AIza-not-a-real-key")
    monkeypatch.delenv("BRIEFREADY_PROVIDER", raising=False)
    monkeypatch.delenv("BRIEFREADY_BASE_URL", raising=False)
    config = settings()
    assert config["provider"] == "gemini"
    assert "googleapis.com" in config["base_url"]


def test_an_nvidia_key_prefix_picks_the_nvidia_endpoint(monkeypatch):
    monkeypatch.setenv("BRIEFREADY_API_KEY", "nvapi-not-a-real-key")
    monkeypatch.delenv("BRIEFREADY_PROVIDER", raising=False)
    monkeypatch.delenv("BRIEFREADY_BASE_URL", raising=False)
    config = settings()
    assert config["provider"] == "openai"
    assert "nvidia" in config["base_url"]


def test_the_environment_still_wins_over_the_key_prefix(monkeypatch):
    monkeypatch.setenv("BRIEFREADY_API_KEY", "AIza-not-a-real-key")
    monkeypatch.setenv("BRIEFREADY_PROVIDER", "openai")
    monkeypatch.setenv("BRIEFREADY_BASE_URL", "https://example.invalid/v1")
    config = settings()
    assert config["provider"] == "openai"
    assert config["base_url"] == "https://example.invalid/v1"
