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
                        OpenAI-compatible endpoint). Inferred from the base URL,
                        or from the key's own prefix (AIza, nvapi-, sk-or-, gsk_),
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

import hashlib
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout

import httpx

from .verify import Candidate

MAX_CLAIMS = 40
TIMEOUT_SECONDS = 6.0
# Total time one call may spend trying, across models and retries. A page that
# waits two minutes for a check is worse than a page that says the check did not
# run, so the whole attempt is on a clock.
CALL_BUDGET_SECONDS = 24.0
CACHE_TTL_SECONDS = 1800.0
CACHE_MAX_ENTRIES = 128

# A second and third model on the same provider, tried when the first one is
# overloaded or rate limited. Same API, same key, so a 429 on one is often not a
# 429 on another, and a demo does not have to wait out a bad minute.
FALLBACK_MODELS = {
    "openai": ("qwen/qwen4-35b-a3b", "z-ai/glm-5.3-flash", "minimaxai/minimax-m3.1-flash"),
    "gemini": ("gemini-2.5-flash",),
}

_CACHE: dict[str, tuple[float, str]] = {}

# A key's own prefix usually says which provider issued it, which is what makes
# "send me either key" work without another round trip. The environment always
# wins; this only fills in what is not set.
KEY_PREFIXES = (
    ("aiza", "gemini", None),
    ("nvapi-", "openai", "https://integrate.api.nvidia.com/v1"),
    ("sk-or-", "openai", "https://openrouter.ai/api/v1"),
    ("gsk_", "openai", "https://api.groq.com/openai/v1"),
)

DEFAULT_BASE_URL = {
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
    "openai": "https://integrate.api.nvidia.com/v1",
}

DEFAULT_MODEL = {
    "gemini": "gemini-2.0-flash",
    # NVIDIA NIM's own catalogue moves: this id is current as of January 2027 and
    # BRIEFREADY_MODEL overrides it without a code change. A small, fast model is
    # the default because extraction is a short structured task and the page is
    # waiting; the bigger model is the fallback when this one is busy.
    "openai": "nvidia/nemotron-3.5-lightning-30b-a3b",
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


def _key() -> str:
    return (os.environ.get("BRIEFREADY_API_KEY") or "").strip()


def _from_key() -> tuple[str | None, str | None]:
    """(provider, base URL) implied by the key's prefix, when it says anything."""
    lowered = _key().casefold()
    for prefix, provider, base in KEY_PREFIXES:
        if lowered.startswith(prefix):
            return provider, base
    return None, None


def _provider() -> str:
    raw = (os.environ.get("BRIEFREADY_PROVIDER") or "").strip().lower()
    if raw in DEFAULT_BASE_URL:
        return raw
    base = (os.environ.get("BRIEFREADY_BASE_URL") or "").strip().lower()
    if "googleapis.com" in base:
        return "gemini"
    key_provider, _ = _from_key()
    if key_provider:
        return key_provider
    return "openai"


def settings() -> dict:
    """The current configuration, without the key itself."""
    provider = _provider()
    _, key_base = _from_key()
    base = os.environ.get("BRIEFREADY_BASE_URL") or key_base or DEFAULT_BASE_URL[provider]
    return {
        "provider": provider,
        "base_url": base.rstrip("/"),
        "model": os.environ.get("BRIEFREADY_MODEL") or DEFAULT_MODEL[provider],
        "has_key": bool(_key()),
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
    """Any OpenAI-compatible chat endpoint.

    ``response_format`` is asked for first, because it is the most reliable way
    to get JSON back. Not every compatible endpoint supports it, and one that
    does not answers 400 rather than ignoring it, so a 4xx is retried once
    without it. The prompt already demands JSON either way.
    """
    url = f"{config['base_url']}/chat/completions"
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    body = {
        "model": config["model"],
        "temperature": 0,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": USER_PROMPT.format(text=text)},
        ],
        "response_format": {"type": "json_object"},
    }
    response = httpx.post(url, headers=headers, json=body, timeout=_timeout_for(budget))
    if response.status_code in (400, 422):
        body.pop("response_format", None)
        response = httpx.post(url, headers=headers, json=body, timeout=_timeout_for(budget))
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"]


RETRY_STATUS = (408, 409, 425, 429, 500, 502, 503, 504, 529)


def _retryable(problem: Exception) -> bool:
    """Whether trying again could work: an overload, a rate limit or a timeout.

    A 400, 401, 403, 404 or 410 is an answer, not a hiccup, so it is not retried.
    """
    status = getattr(getattr(problem, "response", None), "status_code", None)
    if status is None:
        return True  # timeouts and connection errors are worth one more try
    return status in RETRY_STATUS


def _with_retry(call, attempts: int = 1):
    """Call the provider once.

    Retrying lives inside `_raw_completion`, where it shares one time budget with
    the model failover. Retrying out here would multiply that budget, which is how
    a 10-second cap turned into 35 seconds.
    """
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            return call()
        except Exception as problem:
            last = problem
            if attempt == attempts - 1 or not _retryable(problem):
                break
            time.sleep(1.5 * (attempt + 1))
    raise last if last else RuntimeError("no attempt was made")


def _failure_detail(problem: Exception) -> str:
    """A short, safe description of a failed call: status and the provider's line.

    The provider's own error text is the only way to tell a wrong model name from
    a rejected request body without the key, and it never contains the key.
    """
    status = getattr(getattr(problem, "response", None), "status_code", None)
    if status is None:
        return type(problem).__name__
    try:
        body = problem.response.text.strip().replace("\n", " ")
    except Exception:
        body = ""
    return f"HTTP {status}: {body[:160]}" if body else f"HTTP {status}"


def _cache_get(key: str) -> str | None:
    entry = _CACHE.get(key)
    if not entry:
        return None
    stored_at, raw = entry
    if time.time() - stored_at > CACHE_TTL_SECONDS:
        _CACHE.pop(key, None)
        return None
    return raw


def _cache_put(key: str, raw: str) -> None:
    if len(_CACHE) >= CACHE_MAX_ENTRIES:
        oldest = min(_CACHE.items(), key=lambda item: item[1][0])[0]
        _CACHE.pop(oldest, None)
    _CACHE[key] = (time.time(), raw)


def _model_candidates(config: dict) -> list[str]:
    configured = config["model"]
    extra = [model for model in FALLBACK_MODELS.get(config["provider"], ()) if model != configured]
    return [configured] + extra


def _timeout_for(seconds: float) -> httpx.Timeout:
    """A per-request timeout that cannot add up.

    httpx applies its value to each phase separately, so a plain ``timeout=7``
    can spend seven seconds connecting and then seven more reading. The read
    budget here is the time actually left, so a slow provider costs one wait, not
    two.
    """
    read = max(0.8, min(seconds, TIMEOUT_SECONDS))
    return httpx.Timeout(read, connect=min(2.0, read), read=read, write=2.0, pool=2.0)


def _one_completion(
    config: dict, key: str, model: str, system: str, user: str, budget: float = TIMEOUT_SECONDS
) -> str:
    if config["provider"] == "gemini":
        url = f"{config['base_url']}/models/{model}:generateContent"
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json"},
        }
        response = httpx.post(url, params={"key": key}, json=body, timeout=_timeout_for(budget))
        response.raise_for_status()
        return response.json()["candidates"][0]["content"]["parts"][0]["text"]

    url = f"{config['base_url']}/chat/completions"
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    body = {
        "model": model,
        "temperature": 0,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "response_format": {"type": "json_object"},
    }
    response = httpx.post(url, headers=headers, json=body, timeout=_timeout_for(budget))
    if response.status_code in (400, 422):
        body.pop("response_format", None)
        response = httpx.post(url, headers=headers, json=body, timeout=_timeout_for(budget))
    response.raise_for_status()
    return response.json()["choices"][0]["message"]["content"]


def _attempt(system: str, user: str, budget: float) -> str:
    """The provider attempts themselves, bounded by a deadline."""
    config = settings()
    key = _key()
    deadline = time.time() + budget
    last: Exception | None = None
    # One attempt per model beats two attempts on one model: the models are served
    # from different pools, so a busy one is worth stepping past rather than
    # waiting on again.
    for model in _model_candidates(config):
        for attempt in range(1):
            remaining = deadline - time.time()
            if remaining <= 0.5:
                break
            try:
                return _one_completion(config, key, model, system, user, budget=remaining)
            except Exception as problem:
                last = problem
                if not _retryable(problem):
                    # A 400, 401, 404 or 410 is the provider's answer, not a hiccup:
                    # trying another model with the same bad request wastes the budget.
                    raise
                time.sleep(min(1.0 * (2**attempt), max(0.0, deadline - time.time())))
        if time.time() > deadline:
            break
    raise last if last else RuntimeError("the call ran out of time")


def _raw_completion(system: str, user: str, budget: float | None = None) -> str:
    """One completion, with a cache, a retry and a second model.

    The same pasted text is asked about again and again during a demo, and a free
    provider answers 429 or 529 under load. So: the answer is cached on the exact
    prompt for half an hour, a retryable failure is retried with backoff, and a
    model that keeps failing hands over to the next one on the same provider. All
    of it inside one time budget, so the page never hangs on a check.
    """
    config = settings()
    key = _key()
    cache_key = hashlib.sha256(f"{config['provider']}|{system}|{user}".encode()).hexdigest()
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    deadline = time.time() + (budget or CALL_BUDGET_SECONDS)
    last: Exception | None = None
    # One attempt per model beats two attempts on one model: the models are served
    # from different pools, so a busy one is worth stepping past rather than
    # waiting on again.
    for model in _model_candidates(config):
        for attempt in range(1):
            if time.time() > deadline:
                break
            remaining = deadline - time.time()
            if remaining <= 0.5:
                break
            try:
                raw = _one_completion(config, key, model, system, user, budget=remaining)
            except Exception as problem:
                last = problem
                if not _retryable(problem):
                    break
                time.sleep(min(1.0 * (2**attempt), max(0.0, deadline - time.time())))
                continue
            _cache_put(cache_key, raw)
            return raw
        if time.time() > deadline:
            break

    raise last if last else RuntimeError("the call ran out of time")


def available() -> bool:
    """Whether a model is configured at all."""
    return bool(_key())


def call_json(system: str, user: str, budget: float | None = None) -> tuple[dict | None, str]:
    """Ask the configured model for one JSON object.

    Returns ``(payload, note)``. ``payload`` is None when no model is configured
    or the call failed, and the note says which, so the caller can carry on
    without the model and tell the reader it did.
    """
    if not available():
        return None, "No model key is set, so this check was skipped."

    try:
        raw = _with_retry(lambda: _raw_completion(system, user, budget=budget))
    except Exception as problem:
        return None, f"The check did not run ({_failure_detail(problem)})."
    try:
        payload = json.loads(_strip_fences(raw))
    except (ValueError, TypeError):
        return None, "The check's reply was not JSON, so it was skipped."
    if not isinstance(payload, dict):
        return None, "The check's reply was not a JSON object, so it was skipped."
    return payload, ""


def extract_claims(text: str) -> tuple[list[Candidate] | None, str, str]:
    """Propose claims with the configured model.

    Returns ``(claims, extractor, note)``. ``claims`` is None whenever the
    deterministic extractor should run instead: no key, no text, an error, or a
    reply that did not contain usable claims.
    """
    config = settings()
    key = _key()
    if not key:
        return None, "stub", "No model key is set, so the deterministic extractor ran."
    if not (text or "").strip():
        return None, "stub", "Nothing to read, so the deterministic extractor ran."

    try:
        raw = _with_retry(lambda: _raw_completion(SYSTEM_PROMPT, USER_PROMPT.format(text=text)))
    except Exception as problem:  # a provider outage must never break the page
        detail = _failure_detail(problem)
        return (
            None,
            "stub",
            f"The model call failed ({detail}), so the deterministic extractor ran.",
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
