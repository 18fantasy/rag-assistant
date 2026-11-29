from fastapi.testclient import TestClient
from apidemo import app
import apidemo
import pytest
from requests.exceptions import HTTPError, Timeout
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


def test_ask_rejects_whitespace_only():
    assert client.post("/ask", json={"question": "  \t "}).status_code == 422


@pytest.mark.parametrize("模型回答", ["材料里没有。", "材料中没有提到这个问题。"])
def test_ask_clears_sources_for_no_evidence_reply(monkeypatch, 模型回答):
    monkeypatch.setattr(apidemo, "检索", lambda 问题: 预期资料)
    monkeypatch.setattr(apidemo, "问模型", lambda 问题, top: 模型回答)
    response = client.post("/ask", json={"question": "示例"})
    assert response.status_code == 200
    assert response.json() == {"answer": "材料里没有。", "sources": []}


def test_ask_rejects_citation_outside_available_sources(monkeypatch):
    monkeypatch.setattr(apidemo, "检索", lambda 问题: 预期资料)
    monkeypatch.setattr(apidemo, "问模型", lambda 问题, top: "示例结论。[9]")
    response = client.post("/ask", json={"question": "示例"})
    assert response.status_code == 502


@pytest.mark.parametrize("失败,状态码", [(Timeout(), 504), (HTTPError(), 502), (RuntimeError(), 502)])
def test_ask_reports_model_errors(monkeypatch, 失败, 状态码):
    monkeypatch.setattr(apidemo, "检索", lambda 问题: 预期资料)
    def 假模型(问题, top):
        raise 失败
    monkeypatch.setattr(apidemo, "问模型", 假模型)
    response = client.post("/ask", json={"question": "示例"})
    assert response.status_code == 状态码
