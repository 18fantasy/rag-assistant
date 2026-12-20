import asyncio
from 关于工具调用的模型 import 可靠模型调用
import time
import httpx
from openai import APIConnectionError, APIStatusError
import pytest
import 关于工具调用的模型
from 关于工具调用的模型 import 执行工具循环
from langchain_core.messages import AIMessage, ToolMessage
@pytest.mark.parametrize(
    "状态码, 失败次数, 预期次数, 是否成功",
    [
        (503, 0, 1, True),
        (503, 2, 3, True),
        (503, 3, 3, False),
        (401, 1, 1, False),
        (None, 1, 2, True),
    ]
)
def test_可靠模型调用(状态码, 失败次数, 预期次数, 是否成功):
    请求 = httpx.Request("POST", "https://example.com")
    if 状态码 is None:
        故障 = APIConnectionError(request=请求)
    else:
        故障 = APIStatusError(
            "模拟模型调用失败",
            response=httpx.Response(状态码, request=请求),
            body=None
        )
    class 假模型:
        def __init__(self):
            self.调用次数 = 0
        async def ainvoke(self, 消息历史):
            self.调用次数 += 1
            if self.调用次数 <= 失败次数:
                raise 故障
            return AIMessage(content="调用成功")
    模型 = 假模型()
    请求截止时间 = time.monotonic() + 10
    if 是否成功:
        回答 =asyncio.run(关于工具调用的模型.可靠模型调用(模型, [],请求截止时间))
        assert 回答.content == "调用成功"
    else:
        with pytest.raises(type(故障)):
            asyncio.run(关于工具调用的模型.可靠模型调用(模型, [],请求截止时间))
    assert 模型.调用次数 == 预期次数
def test_普通回答():
    class 假模型:
        async def ainvoke(self,消息历史):
            return AIMessage(content = "你好")
    模型 = 假模型()
    会话历史存储 = {}
    最终回答 = asyncio.run(关于工具调用的模型.执行工具循环(模型,"你好",关于工具调用的模型.分派工具,"session_A",会话历史存储))
    assert 最终回答 =="你好"
    assert  len(会话历史存储["session_A"]) == 2
def test_动态超时():
    class 假模型:
        def __init__(self):
            self.已经开始 = False
            self.已经返回 = False
        async def ainvoke(self,消息历史):
            self.已经开始 = True
            await asyncio.sleep(1)
            self.已经返回 = True
            return AIMessage(content="回答完成")
    模型 = 假模型()
    请求截止时间 = time.monotonic() + 0.2
    with pytest.raises(TimeoutError):
        asyncio.run(
            可靠模型调用(
                模型,
                [("human", "你好")],
                请求截止时间
            )
        )
    assert 模型.已经开始 is True
    assert 模型.已经返回 is False
def test_超时后的会话恢复():
    @pytest.mark.parametrize(
        "故障类型, 失败提示",
        [
            (TimeoutError, "本次请求超时，未能完成"),
            (ValueError, "本次请求失败，未能完成"),
        ]
    )
    def test_失败后的会话恢复(故障类型, 失败提示):
        class 假模型:
            def __init__(self):
                self.调用次数 = 0

            async def ainvoke(self, 消息历史):
                self.调用次数 += 1

                if self.调用次数 == 1:
                    return AIMessage(
                        content="",
                        tool_calls=[
                            {
                                "name": "get_question",
                                "args": {"question_id": 5},
                                "id": "call_001"
                            }
                        ]
                    )
                if self.调用次数 == 2:
                    assert isinstance(消息历史[-1], ToolMessage)
                    assert 消息历史[-1].tool_call_id == "call_001"

                    raise 故障类型("模拟故障")

                return AIMessage(content="恢复正常")
        def 假分派工具(工具请求):
            return ToolMessage(
                content="第5题查询成功",
                tool_call_id=工具请求["id"]
            )
        模型 = 假模型()
        旧历史 = [
            ("human", "旧问题"),
            AIMessage(content="旧回答")
        ]
        会话历史存储 = {
            "session_A": list(旧历史)
        }
        with pytest.raises(故障类型, match="模拟故障"):
            asyncio.run(
                执行工具循环(
                    模型,
                    "查询第5题",
                    假分派工具,
                    "session_A",
                    会话历史存储
                )
            )
        消息历史 = 会话历史存储["session_A"]
        assert 模型.调用次数 == 2
        assert 消息历史[:2] == 旧历史
        assert len(消息历史) == 4
        assert 消息历史[2] == ("human", "查询第5题")
        assert 消息历史[3].content == 失败提示
        assert not 消息历史[3].tool_calls
        最终回答 = asyncio.run(
            执行工具循环(
                模型,
                "你好",
                假分派工具,
                "session_A",
                会话历史存储
            )
        )
        assert 最终回答 == "恢复正常"
        assert len(消息历史) == 6
def test_拒绝晚回结果():
    class 假模型:
        def __init__(self):
            self.已经晚回 = False
        async def ainvoke(self, 消息历史):
            try:
                await asyncio.sleep(1)
            except asyncio.CancelledError:
                self.已经晚回 = True
                return AIMessage(content="迟到的回答")
    模型 = 假模型()
    请求截止时间 = time.monotonic() + 0.2
    with pytest.raises(TimeoutError):
        asyncio.run(
            可靠模型调用(
                模型,
                [("human", "你好")],
                请求截止时间
            )
        )
    assert 模型.已经晚回 is True
@pytest.mark.parametrize("混有正常调用", [False, True])
def test_拒绝无效工具调用(混有正常调用):
    class 假模型:
        async def ainvoke(self, 消息历史):
            正常请求 = []
            if 混有正常调用:
                正常请求.append({
                    "name": "get_question",
                    "args": {"question_id": 5},
                    "id": "call_001"
                })
            return AIMessage(
                content="",
                tool_calls=正常请求,
                invalid_tool_calls=[
                    {
                        "name": "get_question",
                        "args": '{"question_id": 8',
                        "id": "call_002",
                        "error": "JSON解析失败"
                    }
                ]
            )
    工具执行记录 = []
    def 假分派工具(工具请求):
        工具执行记录.append(工具请求)
        return ToolMessage(
            content="工具执行成功",
            tool_call_id=工具请求["id"]
        )
    会话历史存储 = {}
    with pytest.raises(ValueError, match="存在无效工具调用"):
        asyncio.run(
            执行工具循环(
                假模型(),
                "查询错题",
                假分派工具,
                "session_A",
                会话历史存储
            )
        )
    assert 工具执行记录 == []
    消息历史 = 会话历史存储["session_A"]
    assert len(消息历史) == 2
    assert 消息历史[1].content == "本次请求失败，未能完成"