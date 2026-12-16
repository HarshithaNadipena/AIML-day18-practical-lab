# Runbook: Hardened Assistant Service

## 1. Service Overview & Observability
- **Endpoints:** `GET /health`, `POST /ask` (requires `X-API-Key` header).
- **Observability Tool:** Track request traces, `model_used`, `degraded` flag, p95 latency, `401`/`429`/`5xx` counts, and token/error rates in your observability platform (e.g., Langfuse / OpenTelemetry / Prometheus + Grafana).

## 2. Alerts & Triage
| Alert | Trigger Condition | Immediate Triage Steps |
| :--- | :--- | :--- |
| **High Degradation Rate** | `degraded == true` on `> 10%` of `/ask` requests over 5m | 1. Check observability traces for `primary_model` timeouts or `429`/`5xx` errors.<br>2. Verify upstream LLM provider status and API key validity.<br>3. If primary is failing, ensure `FALLBACK_MODEL` is healthy and consider rolling back recent model/prompt changes. |
| **Elevated Latency / Timeouts** | p95 latency approaches or exceeds `REQUEST_TIMEOUT_S` | 1. Check slow spans in observability traces.<br>2. Inspect `RATE_LIMIT` and worker concurrency load.<br>3. Roll back any recent prompt bloat or model version change. |
| **Auth / Rate-Limit Spike** | Surge in `401` or `429` responses | 1. Check whether a specific client IP/key is misconfigured or looping.<br>2. Rotate compromised keys via secret/env vars if needed. |

## 3. Rollback Procedure: Model Version
1. Identify the last known-good model identifier in Git/release history or observability logs.
2. Update `PRIMARY_MODEL` (and/or `FALLBACK_MODEL`) in your deployment environment variables / secrets manager (do **not** hardcode in image).
3. Redeploy or restart the container with the updated env vars:
   ```bash
   docker run -d --name assistant-api -p 8000:8000 \
     -e ASSISTANT_API_KEY="your-secret-key" \
     -e PRIMARY_MODEL="<previous-stable-model>" \
     -e FALLBACK_MODEL="<stable-fallback-model>" \
     assistant-api:latest