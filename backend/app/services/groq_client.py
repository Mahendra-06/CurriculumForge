import asyncio
import json
import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.errors import AppError

logger = logging.getLogger(__name__)

# Limit concurrent in-flight Groq requests per worker to avoid 429 bursts
_GROQ_SEMAPHORE = asyncio.Semaphore(2)


@dataclass
class GroqResponse:
    content: dict[str, Any]
    tokens_in: int
    tokens_out: int
    latency_ms: int
    model: str


class GroqClient:
    """Async client for the Groq Cloud OpenAI-compatible chat completions API."""

    def __init__(self, api_key: str | None = None, base_url: str | None = None) -> None:
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.groq_api_key
        self.base_url = (base_url or settings.groq_base_url).rstrip("/")
        self.timeout = settings.groq_timeout_seconds

    async def chat_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        model: str,
        temperature: float = 0.2,
        max_retries: int = 4,
    ) -> GroqResponse:
        """Send a chat completion request expecting a JSON object response."""
        if not self.api_key:
            raise AppError(
                "groq_not_configured",
                "GROQ_API_KEY is not configured on the server.",
                status_code=503,
            )

        settings = get_settings()
        fallback_models = [model]
        for candidate in (
            settings.groq_fast_model,
            "llama-3.1-8b-instant",
        ):
            if candidate and candidate not in fallback_models:
                fallback_models.append(candidate)

        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        last_error: Exception | None = None
        for active_model in fallback_models:
            payload: dict[str, Any] = {
                "model": active_model,
                "temperature": temperature,
                "max_tokens": 4096,
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }

            for attempt in range(max_retries):
                start = time.perf_counter()
                try:
                    async with _GROQ_SEMAPHORE:
                        async with httpx.AsyncClient(timeout=self.timeout) as client:
                            resp = await client.post(url, headers=headers, json=payload)

                    latency_ms = int((time.perf_counter() - start) * 1000)

                    if resp.status_code == 400 and "json_validate_failed" in resp.text and "response_format" in payload:
                        logger.warning("Groq json_validate_failed on %s; retrying without response_format", active_model)
                        payload.pop("response_format", None)
                        last_error = AppError("groq_json_validate_failed", resp.text[:300], status_code=502)
                        continue

                    if resp.status_code == 429 or resp.status_code >= 500:
                        retry_after = resp.headers.get("retry-after")
                        wait_s = float(min(2 ** (attempt + 1), 15))
                        if retry_after:
                            try:
                                wait_s = min(max(float(retry_after) + 1.0, 2.0), 45.0)
                            except ValueError:
                                pass
                        logger.warning(
                            "Groq transient status %s on model %s; retrying in %.1fs",
                            resp.status_code,
                            active_model,
                            wait_s,
                        )
                        await asyncio.sleep(wait_s)
                        last_error = AppError(
                            "groq_rate_limited" if resp.status_code == 429 else "groq_upstream_error",
                            f"Groq API returned HTTP {resp.status_code}",
                            status_code=502,
                        )
                        continue

                    if resp.status_code == 404:
                        logger.warning("Groq model %s not found (404); trying next fallback", active_model)
                        last_error = AppError("groq_model_not_found", resp.text[:300], status_code=502)
                        break

                    if resp.status_code >= 400:
                        raise AppError(
                            "groq_request_error",
                            f"Groq API error ({resp.status_code}): {resp.text[:300]}",
                            status_code=502,
                        )

                    data = resp.json()
                    raw_text = data["choices"][0]["message"]["content"]
                    parsed = _extract_json(raw_text)
                    usage = data.get("usage") or {}
                    return GroqResponse(
                        content=parsed,
                        tokens_in=int(usage.get("prompt_tokens", 0)),
                        tokens_out=int(usage.get("completion_tokens", 0)),
                        latency_ms=latency_ms,
                        model=data.get("model", active_model),
                    )
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_error = exc
                    wait_s = min(2 ** (attempt + 1), 10)
                    logger.warning("Groq network error (%s); retrying in %ss", exc, wait_s)
                    await asyncio.sleep(wait_s)
                except (KeyError, ValueError, json.JSONDecodeError) as exc:
                    raise AppError(
                        "groq_invalid_json",
                        f"Model returned invalid JSON: {exc}",
                        status_code=502,
                    ) from exc

            logger.warning("Model %s exhausted retries; trying fallback if available.", active_model)

        raise AppError(
            "groq_unavailable",
            f"Groq API failed after retries and fallbacks: {last_error}",
            status_code=503,
        )


def _extract_json(raw_text: str) -> dict[str, Any]:
    """Parse JSON from model output, stripping markdown code fences if present."""
    text = raw_text.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    parsed = json.loads(text)
    if not isinstance(parsed, dict):
        raise ValueError("Expected top-level JSON object")
    return parsed
