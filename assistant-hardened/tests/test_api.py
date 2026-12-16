from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
HEADERS = {"X-API-Key": "dev-secret-key"}


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_auth_required():
    res = client.post("/ask", json={"question": "Hello"})
    assert res.status_code == 401


def test_fallback_and_graceful_degradation():
    fb = client.post("/ask", headers=HEADERS, json={"question": "Hi", "fail_mode": "primary_down"})
    assert fb.status_code == 200
    assert fb.json()["degraded"] is True

    deg = client.post("/ask", headers=HEADERS, json={"question": "Hi", "fail_mode": "all_down"})
    assert deg.status_code == 200
    assert deg.json()["model_used"] == "graceful-fallback"
    assert "temporary upstream issues" in deg.json()["answer"].lower()