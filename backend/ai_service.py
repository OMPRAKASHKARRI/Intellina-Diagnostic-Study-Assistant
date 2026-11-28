"""Thin wrapper around the Groq SDK. Never imported by the retrieval path."""
import json
import logging
import re
import time
from typing import Any

import config
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    InternalServerError,
    RateLimitError,
)

log = logging.getLogger("intellina.ai")
_MAX_RETRIES = 2
_RETRYABLE_ERRORS = (APIConnectionError, APITimeoutError, InternalServerError, RateLimitError)

GROUNDING_SYSTEM_PROMPT = """You are an educational assistant.

Use ONLY the provided student study material.

Never use external knowledge.

If the provided context does not contain the answer, explicitly state that the uploaded material does not cover this topic.

Every factual explanation must include source filename and page number.

Never invent citations."""


class AIUnavailable(Exception):
    """Raised when Groq is not configured or a call fails."""


def is_available() -> bool:
    return bool(config.GROQ_API_KEY)


def _generate(system: str, prompt: str, temperature: float, json_mode: bool) -> str:
    if not is_available():
        raise AIUnavailable("GROQ_API_KEY is not set")

    client = Groq(api_key=config.GROQ_API_KEY, timeout=30.0, max_retries=0)
    request = {
        "model": config.GROQ_MODEL,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}],
        "temperature": temperature,
    }
    if json_mode:
        request["response_format"] = {"type": "json_object"}

    for attempt in range(_MAX_RETRIES + 1):
        try:
            response = client.chat.completions.create(**request)
            choices = response.choices
            text = choices[0].message.content if choices else None
            if not isinstance(text, str) or not text.strip():
                raise AIUnavailable("Empty response from Groq")
            return text.strip()
        except AIUnavailable:
            raise
        except AuthenticationError as exc:
            log.error("Groq authentication failed (status=%s)", exc.status_code)
            raise AIUnavailable("Groq authentication failed; check GROQ_API_KEY.") from exc
        except _RETRYABLE_ERRORS as exc:
            status = getattr(exc, "status_code", None)
            if attempt < _MAX_RETRIES:
                delay = 0.5 * (2 ** attempt)
                log.warning("Temporary Groq failure (%s, status=%s); retry %d/%d in %.1fs",
                            type(exc).__name__, status, attempt + 1, _MAX_RETRIES, delay)
                time.sleep(delay)
                continue
            log.error("Groq remained unavailable after %d retries (%s, status=%s)",
                      _MAX_RETRIES, type(exc).__name__, status)
            raise AIUnavailable("Groq is temporarily unavailable; try again shortly.") from exc
        except APIStatusError as exc:
            log.error("Groq request failed (status=%s)", exc.status_code)
            raise AIUnavailable(f"Groq request failed with status {exc.status_code}.") from exc
        except Exception as exc:
            log.error("Unexpected Groq client failure (%s)", type(exc).__name__)
            raise AIUnavailable("Groq request failed unexpectedly.") from exc

    raise AIUnavailable("Groq is temporarily unavailable; try again shortly.")


def generate_text(system: str, prompt: str, temperature: float = 0.2) -> str:
    return _generate(system, prompt, temperature, json_mode=False)


def generate_json(system: str, prompt: str, temperature: float = 0.2) -> Any:
    raw = _generate(system, prompt, temperature, json_mode=True)
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.M).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        log.warning("Groq returned invalid JSON (line=%s, column=%s)", exc.lineno, exc.colno)
        raise AIUnavailable(f"Groq returned invalid JSON: {exc.msg}") from exc
