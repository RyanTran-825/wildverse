"""Test đầu tiên: không cần database, chỉ kiểm tra app khởi động và trả lời đúng.

TestClient giả lập một trình duyệt gọi API mà không cần chạy server thật.
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_docs_available():
    response = client.get("/openapi.json")
    assert response.status_code == 200
    assert response.json()["info"]["title"] == "WILDVERSE API"
