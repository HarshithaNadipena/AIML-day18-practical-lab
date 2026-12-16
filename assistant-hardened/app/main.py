import logging
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings
from app.resilience import generate_with_fallback

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("assistant.api")

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="Hardened Assistant API", version="1.0.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=4000)
    fail_mode: str | None = Field(default=None, pattern="^(primary_down|rate_limit|all_down)?$")


class AskResponse(BaseModel):
    answer: str
    model_used: str
    degraded: bool
    latency_ms: float


async def verify_api_key(x_api_key: str | None = Header(default=None, alias="X-API-Key")) -> str:
    if not x_api_key or x_api_key != settings.api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header",
        )
    return x_api_key


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "primary_model": settings.primary_model,
        "fallback_model": settings.fallback_model,
    }


@app.post("/ask", response_model=AskResponse, dependencies=[Depends(verify_api_key)])
@limiter.limit(settings.rate_limit)
async def ask(request: Request, payload: AskRequest):
    result = await generate_with_fallback(
        prompt=payload.question,
        primary_model=settings.primary_model,
        fallback_model=settings.fallback_model,
        timeout_s=settings.request_timeout_s,
        fail_mode=payload.fail_mode,
    )
    # Hook your observability tracer/logger here (e.g., Langfuse trace / OpenTelemetry span)
    logger.info(
        "ask_completed | model_used=%s | degraded=%s | latency_ms=%s",
        result["model_used"],
        result["degraded"],
        result["latency_ms"],
    )
    return AskResponse(**result)