import json
from pathlib import Path

import pytest

import 检索 as rag
from 本地向量构建 import 保存结果


块 = [
    {"file": "README.md", "idx": 0, "text": "采购说明"},
    {"file": "notes.md", "idx": 0, "text": "采购记录"},
]
向量 = [[1.0, 0.0], [0.0, 1.0]]


@pytest.fixture
def 小索引(tmp_path, monkeypatch):
    文件 = tmp_path / "本地向量.json"
    内容 = {
        "模型": rag.嵌入模型, "索引指纹": rag.索引指纹(块),
        "向量指纹": rag.向量指纹(向量), "向量": 向量,
    }
    monkeypatch.setattr(rag, "全部块", 块)
    monkeypatch.setattr(rag, "向量路径", 文件)
    rag.加载向量.cache_clear()
    yield 文件, 内容
    rag.加载向量.cache_clear()


def test_向量数量相同但换序也会拒绝(小索引):
    文件, 内容 = 小索引
    文件.write_text(json.dumps(内容), encoding="utf-8")
    assert rag.加载向量() == 向量
    rag.加载向量.cache_clear()
    文件.write_text(json.dumps(内容 | {"向量": 向量[::-1]}), encoding="utf-8")
    with pytest.raises(RuntimeError, match="内容或顺序"):
        rag.加载向量()


def test_历史文件可按原有指纹读取(小索引):
    文件, 内容 = 小索引
    del 内容["向量指纹"]
    文件.write_text(json.dumps(内容), encoding="utf-8")
    assert rag.加载向量() == 向量


def test_维度不一致拒绝打分():
    with pytest.raises(ValueError):
        rag.余弦([1.0, 1.0], [1.0])


def test_字面兜底丢掉零分块(小索引, monkeypatch):
    def 模拟向量错误(问题):
        raise RuntimeError("本地向量不可用")
    monkeypatch.setattr(rag, "向量打分", 模拟向量错误)
    assert rag.建权重({"采购"})["采购"] > 0
    assert rag.检索RRF("完全无关") == []


def test_根目录与项目README分别定位且裸名称保留歧义(小索引, monkeypatch):
    assert rag.匹配README("README 怎么看") == {"README.md"}
    monkeypatch.setattr(rag, "全部块", 块 + [{"file": "money-ledger/README.md", "idx": 0}])
    assert rag.匹配README("根目录 README.md 怎么看") == {"README.md"}
    assert rag.匹配README("money-ledger 的 README 怎么看") == {"money-ledger/README.md"}
    assert not rag.匹配README("README.md 怎么看")


def test_向量替换失败时恢复原索引(tmp_path, monkeypatch):
    索引 = tmp_path / "索引.json"
    向量文件 = tmp_path / "本地向量.json"
    索引.write_bytes(b"old index")
    向量文件.write_bytes(b"old vectors")
    替换 = Path.replace

    def 模拟替换(来源, 目标):
        if 目标 == 向量文件:
            raise PermissionError("目标占用")
        return 替换(来源, 目标)

    monkeypatch.setattr(Path, "replace", 模拟替换)
    with pytest.raises(PermissionError):
        保存结果(索引, 向量文件, 块, {"向量": 向量}, True)
    assert 索引.read_bytes() == b"old index"
    assert 向量文件.read_bytes() == b"old vectors"
