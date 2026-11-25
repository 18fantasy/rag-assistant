from fastapi.testclient import TestClient
from apidemo import app
import apidemo
client = TestClient(app)
预期资料 =[(0.8, {"file": "报表.md", "text": "占比是该方式的花费除以总花费。"}),]
def test_ask_rejects_empty_question():
    response = client.post("/ask", json={"question": ""})
    assert response.status_code == 422
def test1():
    response = client.post("/ask", json={"question":123})
    assert response.status_code == 422
def test_ask_returns_answer_and_sources(monkeypatch):
    def 假检索(问题):
        return 预期资料
    def 假模型(问题, top):
        assert 问题 =="支付方式的占比怎么算？"
        assert top == 预期资料
        return "用该支付方式的花费除以总花费。[1]"

    monkeypatch.setattr(apidemo, "检索", 假检索)
    monkeypatch.setattr(apidemo, "问模型", 假模型)

    response = client.post("/ask", json={"question": "支付方式的占比怎么算？"})
    assert response.status_code == 200

    data = response.json()
    assert data["answer"] == "用该支付方式的花费除以总花费。[1]"
    assert data["sources"] == [
        {"id": 1, "file": "报表.md", "text": "占比是该方式的花费除以总花费。"}]
