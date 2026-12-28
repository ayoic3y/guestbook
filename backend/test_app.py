from app import app


def test_health():
    client = app.test_client()
    response = client.get('/api/health')
    assert response.status_code == 200
    assert response.get_json() == {"status": "OK"}


def test_empty_message_rejected():
    client = app.test_client()
    response = client.post('/api/messages', json={"name": "", "message": ""})
    assert response.status_code == 400
