import asyncio
import logging
import random
import time
from typing import Any

logger = logging.getLogger("assistant.resilience")


class UpstreamError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        super().__init__(f"HTTP {status_code}: {message}")


async def _invoke_model(model_name: str, prompt: str, fail_mode: str | None) -> str:
    """Replace this body with your actual LLM client call."""
    if fail_mode == "primary_down" and model_name == "primary-llm-v1":
        raise UpstreamError(503, "Primary model temporarily unavailable")
    if fail_mode == "rate_limit" and model_name == "primary-llm-v1":
        raise UpstreamError(429, "Rate limit hit on primary model")
    if fail_mode == "all_down":
        raise UpstreamError(503, f"{model_name} unavailable")

    await asyncio.sleep(0.05)
    return f"[{model_name}] Answer for: {prompt}"


async def generate_with_fallback(
    prompt: str,
    primary_model: str,
    fallback_model: str,
    timeout_s: float,
    max_retries: int = 2,
    fail_mode: str | None = None,
) -> dict[str, Any]:
    start = time.perf_counter()

    # 1. Try primary model with timeout + backoff/jitter
    for attempt in range(1, max_retries + 1):
        try:
            answer = await asyncio.wait_for(
                _invoke_model(primary_model, prompt, fail_mode),
                timeout=timeout_s,
            )
            return {
                "answer": answer,
                "model_used": primary_model,
                "degraded": False,
                "latency_ms": round((time.perf_counter() - start) * 1000, 1),
            }
        except (asyncio.TimeoutError, UpstreamError) as exc:
            logger.warning(
                "Primary model '%s' attempt %d/%d failed: %s",
                primary_model,
                attempt,
                max_retries,
                exc,
            )
            if attempt < max_retries:
                backoff = min(2.0, 0.2 * (2 ** (attempt - 1))) + random.uniform(0.0, 0.1)
                await asyncio.sleep(backoff)

    # 2. Fallback model attempt
    try:
        logger.info("Switching to fallback model '%s'", fallback_model)
        effective_fail = None if fail_mode in ("primary_down", "rate_limit") else fail_mode
        answer = await asyncio.wait_for(
            _invoke_model(fallback_model, prompt, effective_fail),
            timeout=timeout_s,
        )
        return {
            "answer": answer,
            "model_used": fallback_model,
            "degraded": True,
            "latency_ms": round((time.perf_counter() - start) * 1000, 1),
        }
    except (asyncio.TimeoutError, UpstreamError) as exc:
        logger.error("Fallback model '%s' also failed: %s", fallback_model, exc)

    # 3. Graceful degradation message (never crash with unhandled 500)
    return {
        "answer": (
            "I'm experiencing high demand or temporary upstream issues right now. "
            "Please try again in a moment, or check our status/docs while service recovers."
        ),
        "model_used": "graceful-fallback",
        "degraded": True,
        "latency_ms": round((time.perf_counter() - start) * 1000, 1),
    }