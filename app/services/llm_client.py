"""Shared Google AI Studio (google-genai) client with Pydantic structured output support."""

from __future__ import annotations

import logging
import time
from typing import Type, TypeVar

from pydantic import BaseModel

from app.config import get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiConfigError(RuntimeError):
    """Raised when GEMINI_API_KEY is missing or invalid."""


def generate_structured(
    prompt: str,
    response_schema: Type[T],
    system_instruction: str | None = None,
    temperature: float = 0.2,
    max_retries: int = 3,
) -> T:
    """Invoke Gemini 2.5 Flash and parse the response into a strict Pydantic model."""
    settings = get_settings()
    if not settings.has_gemini:
        raise GeminiConfigError(
            "GEMINI_API_KEY is not configured. Add your free Google AI Studio key in Settings or .env."
        )

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=response_schema,
        temperature=temperature,
        system_instruction=system_instruction,
    )

    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            response = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=config,
            )
            if getattr(response, "parsed", None) is not None:
                parsed = response.parsed
                if isinstance(parsed, response_schema):
                    return parsed
                return response_schema.model_validate(parsed)

            raw_text = (response.text or "").strip()
            if not raw_text:
                raise ValueError("Empty response received from Gemini.")
            return response_schema.model_validate_json(raw_text)
        except Exception as exc:
            last_exc = exc
            err_msg = str(exc).lower()
            is_transient = any(
                token in err_msg for token in ("429", "rate", "quota", "503", "500", "timeout", "unavailable")
            )
            if attempt < max_retries and is_transient:
                wait_s = 2 ** attempt
                logger.warning("Gemini transient error (%s). Retrying in %ss...", exc, wait_s)
                time.sleep(wait_s)
                continue
            raise

    raise RuntimeError(f"Gemini structured call failed after {max_retries} attempts: {last_exc}")
