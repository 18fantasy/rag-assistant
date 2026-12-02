from fastapi.testclient import TestClient
from question_demo import app

client = TestClient(app)
def test_ask_question_id():
    response = client.get("/question/5")
    assert response.status_code == 200
    assert response.json() == {
        "id": 5,
        "content": "路径参数写在 URL 的哪里？",
        "topic": "FastAPI",
    }
def test_ask_question_notfound():
    response = client.get("/question/999")
    assert response.status_code == 404
def test_ask_question_not_matching():
    response = client.get("/questions?topic=java")
    assert response.status_code == 200
    assert response.json() == []