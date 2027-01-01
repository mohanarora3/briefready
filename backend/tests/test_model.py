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
    from app import model as model_module

    monkeypatch.setattr(model_module.time, "sleep", lambda seconds: None)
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


def test_an_overloaded_provider_is_retried(monkeypatch):
    """A 529 from the provider is a hiccup, not an answer."""
    import httpx

    from app import model as model_module

    calls = {"n": 0}

    def flaky(config, key, model, system, user, budget=None):
        calls["n"] += 1
        if calls["n"] < 3:
            request = httpx.Request("POST", "https://example.invalid")
            response = httpx.Response(529, request=request, text="overloaded")
            raise httpx.HTTPStatusError("overloaded", request=request, response=response)
        return '{"claims":[{"point":"Five pages","quote":"five pages"}]}'

    monkeypatch.setenv("BRIEFREADY_API_KEY", "nvapi-not-a-real-key")
    monkeypatch.setattr(model_module, "_one_completion", flaky)
    monkeypatch.setattr(model_module.time, "sleep", lambda seconds: None)
    model_module._CACHE.clear()
    claims, extractor, note = model_module.extract_claims("It has five pages.")
    assert claims
    assert calls["n"] == 3
    assert extractor.startswith("model:")


def test_a_bad_request_is_not_retried(monkeypatch):
    import httpx

    from app import model as model_module

    calls = {"n": 0}

    def rejected(config, key, model, system, user, budget=None):
        calls["n"] += 1
        request = httpx.Request("POST", "https://example.invalid")
        response = httpx.Response(400, request=request, text="bad body")
        raise httpx.HTTPStatusError("bad request", request=request, response=response)

    monkeypatch.setenv("BRIEFREADY_API_KEY", "nvapi-not-a-real-key")
    monkeypatch.setattr(model_module, "_one_completion", rejected)
    monkeypatch.setattr(model_module.time, "sleep", lambda seconds: None)
    model_module._CACHE.clear()
    claims, extractor, note = model_module.extract_claims("It has five pages.")
    assert claims is None
    # A rejected request is not retried on the same model; at most each model is
    # tried once, so a bad request cannot turn into a retry storm.
    assert calls["n"] <= len(model_module.FALLBACK_MODELS["openai"]) + 1
    assert "HTTP 400" in note


def test_the_same_prompt_is_cached_and_costs_no_second_call(monkeypatch):
    from app import model as model_module

    calls = {"n": 0}

    def once(config, key, model, system, user, budget=None):
        calls["n"] += 1
        return '{"claims":[{"point":"Five pages","quote":"five pages"}]}'

    monkeypatch.setenv("BRIEFREADY_API_KEY", "nvapi-not-a-real-key")
    monkeypatch.setattr(model_module, "_one_completion", once)
    model_module._CACHE.clear()
    first = model_module.call_json("system", "user text")
    second = model_module.call_json("system", "user text")
    assert first == second
    assert calls["n"] == 1


def test_an_overloaded_model_hands_over_to_the_next_one(monkeypatch):
    import httpx

    from app import model as model_module

    tried = []

    def one_completion(config, key, model, system, user, budget=None):
        tried.append(model)
        if len(tried) <= 2:  # the first two models are busy
            request = httpx.Request("POST", "https://example.invalid")
            response = httpx.Response(529, request=request, text="overloaded")
            raise httpx.HTTPStatusError("overloaded", request=request, response=response)
        return '{"checks":[]}'

    monkeypatch.setenv("BRIEFREADY_API_KEY", "nvapi-not-a-real-key")
    monkeypatch.setattr(model_module, "_one_completion", one_completion)
    monkeypatch.setattr(model_module.time, "sleep", lambda seconds: None)
    model_module._CACHE.clear()
    payload, note = model_module.call_json("system", "a different user text")
    assert payload == {"checks": []}
    assert tried[0] != tried[-1]
