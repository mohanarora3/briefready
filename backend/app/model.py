"""One provider-agnostic model call, behind one function.

BriefReady works without a model. Set a key and the model proposes the claims
instead of the deterministic extractor; the quote gate still decides what is
confirmed, so a model can read a messy message better but can never invent an
agreement.

Everything is configured by environment variables, so the same image runs with
Gemini, NVIDIA NIM, OpenRouter, Groq or nothing at all:

  BRIEFREADY_API_KEY    the key. With no key nothing changes: the deterministic
                        extractor runs and the app behaves exactly as before.
  BRIEFREADY_PROVIDER   "gemini" (Google's own API) or "openai" (any
                        OpenAI-compatible endpoint). Inferred from the base URL
                        when it is not set.
  BRIEFREADY_BASE_URL   the endpoint root. Defaults:
                          gemini -> https://generativelanguage.googleapis.com/v1beta
                          openai -> https://integrate.api.nvidia.com/v1
  BRIEFREADY_MODEL      the model name. Defaults per provider, and worth setting:
                        model names move faster than this code.

Any failure - no key, a timeout, a rate limit, a reply that is not the JSON we
asked for - returns None and the caller falls back to the deterministic
extractor. The deployed app never depends on a provider being up.
"""

from __future__ import annotations

import json
import os

import httpx

from .verify import Candidate

MAX_CLAIMS = 40
TIMEOUT_SECONDS = 25.0

DEFAULT_BASE_URL = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "openai": "https://integrate.api.nvidia.com/v1",
}

DEFAULT_MODEL = {
    "gemini": "gemini-2.0-flash",
    "openai": "meta/llama-3.3-70b-instruct",
}

SYSTEM_PROMPT = (
    "You read a client's project message and extract the requirements it actually "
    "states. Reply with JSON only, in this shape:\n"
    '{"claims": [{"point": "one requirement, in plain words", '
    '"quote": "the exact words from the message"}]}\n'
    "The quote must be copied character for character from the message, including "
    "its punctuation. Never paraphrase a quote, never merge two sentences, never "
    "fix spelling. If you cannot copy it exactly, leave that claim out. A separate "
    "check compares every quote against the message and discards anything that does "
    "not match, so an invented quote is wasted work, not a risk."
)

USER_PROMPT = "The client's message:\n\n{text}"


def _provider() -> str:
    raw = (os.environ.get("BRIEFREADY_PROVIDER") or "").strip().lower()
    if raw in DEFAULT_BASE_URL:
        return raw
    base = (os.environ.get("BRIEFREADY_BASE_URL") or "").strip().lower()
    if "googleapis.com" in base:
        return "gemini"
    return "openai"


def settings() -> dict:
    """The current configuration, without the key itself."""
    provider = _provider()
    return {
        "provider": provider,
        "base_url": (os.environ.get("BRIEFREADY_BASE_URL") or DEFAULT_BASE_URL[provider]).rstrip("/"),
        "model": os.environ.get("BRIEFREADY_MODEL") or DEFAULT_MODEL[provider],
        "has_key": bool((os.environ.get("BRIEFREADY_API_KEY") or "").strip()),
    }


def extractor_name() -> str:
    """What the extractor is right now, for /api/health and the interface."""
    config = settings()
    if not config["has_key"]:
        return "stub"
    return f"model:{config['provider']}/{config['model']}"


def _strip_fences(text: str) -> str:
    body = (text or "").strip()
    if body.startswith("```"):
        body = body.split("\n", 1)[1] if "\n" in body else body
        if body.rstrip().endswith("```"):
            body = body.rstrip()[:-3]
    return body.strip()


def _parse_claims(raw: str) -> list[Candidate] | None:
    """Turn the model's reply into candidates, or None if it is not usable."""
    try:
        payload = json.loads(_strip_fences(raw))
    except (ValueError, TypeError):
        return None

    claims = payload.get("claims") if isinstance(payload, dict) else None
    if not isinstance(claims, list):
        return None

    found: list[Candidate] = []
    for entry in claims:
        if not isinstance(entry, dict):
            continue
        point = str(entry.get("point") or "").strip()
        quote = str(entry.get("quote") or "").strip()
        if not point or not quote:
            continue
        found.append(Candidate(point=point, quote=quote))
        if len(found) >= MAX_CLAIMS:
            break
    return found


def _call_gemini(config: dict, key: str, text: str) -> str:
    url = f"{config['base_url']}/models/{config['model']}:generateContent"
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": USER_PROMPT.format(text=text)}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
    }
    response = httpx.post(
        url, params={"key": key}, json=body, timeout=TIMEOUT_SECONDS
    )
    response.raise_for_status()
    data = response.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _call_openai(config: dict, key: str, text: str) -> str:
    url = f"{config['base_url']}/chat/completions"
    body = {
        "model": config["model"],
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_PROMPT.format(text=text)},
        ],
        "response_format": {"type": "json_object"},
    }
    response = httpx.post(
        url,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        json=body,
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


def extract_claims(text: str) -> tuple[list[Candidate] | None, str, str]:
    """Propose claims with the configured model.

    Returns ``(claims, extractor, note)``. ``claims`` is None whenever the
    deterministic extractor should run instead: no key, no text, an error, or a
    reply that did not contain usable claims.
    """
    config = settings()
    key = (os.environ.get("BRIEFREADY_API_KEY") or "").strip()
    if not key:
        return None, "stub", "No model key is set, so the deterministic extractor ran."
    if not (text or "").strip():
        return None, "stub", "Nothing to read, so the deterministic extractor ran."

    try:
        raw = _call_gemini(config, key, text) if config["provider"] == "gemini" else _call_openai(
            config, key, text
        )
    except Exception as problem:  # a provider outage must never break the page
        reason = type(problem).__name__
        return (
            None,
            "stub",
            f"The model call failed ({reason}), so the deterministic extractor ran.",
        )

    claims = _parse_claims(raw)
    if not claims:
        return (
            None,
            "stub",
            "The model reply did not contain usable claims, so the deterministic extractor ran.",
        )

    label = f"model:{config['provider']}/{config['model']}"
    return claims, label, f"The model proposed {len(claims)} claims; the quote gate checked every one."
