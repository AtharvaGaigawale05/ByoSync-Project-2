from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "module": "active_liveness",
        "version": "0.1.0",
    }


def test_start_challenge_endpoint_returns_standard_shape():
    response = client.post(
        "/start_challenge",
        json={"user_id": "demo_user", "purpose": "pytest", "sequence_length": 2},
    )

    payload = response.json()
    assert response.status_code == 200
    assert payload["module"] == "active_liveness"
    assert payload["decision"] == "pass"
    assert payload["activity_event"]["action"] == "start_challenge"
    assert len(payload["metadata"]["sequence"]) == 2


def test_live_page_loads():
    response = client.get("/live")

    assert response.status_code == 200
    assert "Active Liveness Live Check" in response.text
    assert "Record 8s and verify" in response.text
