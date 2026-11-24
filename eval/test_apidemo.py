from fastapi.testclient import TestClient
from apidemo import app

client = TestClient(app)

def test_ask_rejects_empty_question():
    response = client.post("/ask", json={"question": ""})
    assert response.status_code == 422
def test1():
    response = client.post("/ask", json={"question":123})
    assert response.status_code == 422
