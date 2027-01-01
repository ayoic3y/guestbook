from fastapi.testclient import TestClient
from app import app

client = TestClient(app)


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "OK"}


def test_empty_message_rejected():
    res = client.post("/api/messages", json={"name": "", "message": ""})
    assert res.status_code == 400
