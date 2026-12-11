def test_health_returns_ok_when_database_is_up(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_docs_page_is_served(client):
    assert client.get("/docs").status_code == 200
