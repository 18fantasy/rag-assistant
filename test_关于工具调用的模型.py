import asyncio
import json
from 关于工具调用的模型 import 分派工具
import pytest
import 关于工具调用的模型
from fastapi import HTTPException
from 关于工具调用的模型 import 执行工具循环 as 异步执行工具循环
from langchain_core.messages import AIMessage, ToolMessage

def 执行工具循环(*args):
    return asyncio.run(异步执行工具循环(*args))

def test_分派工具_正常查题(monkeypatch):

    def 假查题(题号):
        return {
            "question_id": 题号,
            "question": "这是一道测试题"
        }
    monkeypatch.setattr(
        关于工具调用的模型,
    "get_question",
    假查题
    )
    请求 = {
        "name": "get_question",
        "args": {"question_id": 12},
        "id": "call_001"
    }
    消息 = 关于工具调用的模型.分派工具(请求)

    assert 消息.tool_call_id == "call_001"

    结果 = json.loads(消息.content)

    assert 结果["question_id"] == 12
    assert 结果["question"] == "这是一道测试题"
def test_分派工具_查无此题(monkeypatch):
    def 假查题(题号):
        raise HTTPException(
            status_code=404,
            detail="题目不存在"
        )
    monkeypatch.setattr(
        关于工具调用的模型,
        "get_question",
        假查题
    )
    请求 = {
        "name": "get_question",
        "args": {"question_id": 999},
        "id": "call_002"
    }
    消息 = 关于工具调用的模型.分派工具(请求)
    assert 消息.tool_call_id == "call_002"
    结果 = json.loads(消息.content)
    assert 结果 =={"error":"题目不存在"}
def test_普通回答():
    会话历史存储 = {}
    class 假模型:
        def __init__(self, 预设回答):
            self.预设回答 = list(预设回答)
            self.调用次数 = 0
            self.收到的消息历史 = []
        async def ainvoke(self, 消息历史):
            self.调用次数 += 1
            self.收到的消息历史.append(list(消息历史))
            return self.预设回答.pop(0)
    模型 = 假模型([AIMessage(content="你好")])
    def 不应该调用工具(工具请求):
        raise AssertionError("不应该调用工具")
    结果 = 执行工具循环(模型,"你好",不应该调用工具,"test_普通回答",会话历史存储)
    assert 结果 == "你好"
    assert 模型.调用次数 == 1
def test_多次工具调用():
    会话历史存储 = {}

    class 假模型:
        def __init__(self,预设回答):
            self.预设回答 = list(预设回答)
            self.调用次数 = 0
            self.收到的消息历史 = []
        async def ainvoke(self,消息历史):
            self.调用次数 +=1
            self.收到的消息历史.append(list(消息历史))
            return self.预设回答.pop(0)
    模型 = 假模型([AIMessage(
    content="",
    tool_calls=[
        {
            "name": "get_question",
            "args": {"question_id": 5},
            "id": "call_001",
            "type": "tool_call"
        }
    ,{ "name": "get_question",
            "args": {"question_id": 999},
            "id": "call_002",
            "type": "tool_call"},
        { "name": "get_question",
            "args": {"question_id": 8},
            "id": "call_003",
            "type": "tool_call"
          }
    ]
),
    AIMessage(content="三道题查询完成")
    ])
    工具回执列表 = []
    def 假分派工具(工具请求):
        题号 = 工具请求["args"]["question_id"]
        if 题号 == 999 :
            工具结果 = "结果不存在"
        else:
            工具结果 = f"题目内容：第{题号}题"
        消息 = ToolMessage(content=工具结果,
                          tool_call_id=工具请求["id"])
        工具回执列表.append(消息)
        return 消息
    结果 = 执行工具循环(模型,"查询题目",假分派工具,"test_多次工具调用",会话历史存储)
    assert 结果 == "三道题查询完成"
    assert 模型.调用次数 == 2
    assert len(工具回执列表)==3
    assert [消息.content for 消息 in 工具回执列表] == [
    "题目内容：第5题",
    "结果不存在",
    "题目内容：第8题"]
    assert [消息.tool_call_id for 消息 in 工具回执列表] ==[
    "call_001",
    "call_002",
    "call_003"
]
    第二次历史 = 模型.收到的消息历史[1]
    assert len(第二次历史) == 5
def test_跨轮工具调用():
    会话历史存储 = {}
    class 假模型:
        def __init__(self,预设回答):
            self.预设回答 = list(预设回答)
            self.调用次数 = 0
            self.收到的消息历史 = []
        async def ainvoke(self,消息历史):
            self.调用次数 +=1
            self.收到的消息历史.append(list(消息历史))
            return self.预设回答.pop(0)
    工作回执列表 = []
    模型 = 假模型([AIMessage(content="",
    tool_calls=[
        {
            "name": "get_question",
            "args": {"question_id": 5},
            "id": "call_001",
            "type": "tool_call"
        }]),AIMessage(content="",tool_calls=[
        { "name": "get_question",
            "args": {"question_id": 8},
            "id": "call_002",
            "type": "tool_call"
          }]),
     AIMessage(content="两轮查询完成")])
    def 假分派工具(工具请求):
        题号 = 工具请求["args"]["question_id"]
        if 题号 != 5 and 题号 != 8:
            工具结果 =  "题号不存在"
        else:
            工具结果 = f"题目内容：第{题号}题"
        消息 = ToolMessage(content=工具结果,
                           tool_call_id=工具请求["id"])
        工作回执列表.append(消息)
        return 消息
    结果 = 执行工具循环(模型,"查询第5题和第8题",假分派工具, "test_跨轮工具调用", 会话历史存储)
    assert 结果 == "两轮查询完成"
    assert 模型.调用次数 == 3

    assert len(工作回执列表) == 2

    assert [消息.content for 消息 in 工作回执列表] == [
        "题目内容：第5题",
        "题目内容：第8题"
    ]

    assert [消息.tool_call_id for 消息 in 工作回执列表] == [
        "call_001",
        "call_002"
    ]
def test_分派工具_按知识点查题(monkeypatch):
    会话历史存储 = {}
    def 假查题(topic):
        return [
            {
                "id":8,
                "content":"什么是向量检索",
                "topic":topic
            }
        ]
    monkeypatch.setattr(
        关于工具调用的模型,
        "list_questions",
        假查题
    )
    请求 = {
        "name":"list_questions",
        "args":{"topic":"RAG"},
        "id":"call_002",
    }
    消息 = 关于工具调用的模型.分派工具(请求)
    assert 消息.tool_call_id == "call_002"
    结果 = json.loads(消息.content)
    assert 结果 == [
        {
            "id": 8,
            "content": "什么是向量检索",
            "topic": "RAG"
        }
    ]
@pytest.mark.parametrize(
    "参数,预期错误",
    [
        ({},"缺少知识点"),
        ({"topic":123},"知识点必须是字符串"),
        ({"topic":" "},"知识点不能为空")
    ]
)
def test_list_questions参数异常(monkeypatch,参数,预期错误):
    会话历史存储 = {}
    请求 = {
        "name": "list_questions",
        "args": 参数,
        "id": "call_test"
    }

    消息 = 分派工具(请求)
    assert 消息.tool_call_id == "call_test"
    结果 = json.loads(消息.content)
    assert 结果 =={"error":预期错误}
def test_跨轮工具(monkeypatch):
    class 假模型:
        def __init__(self, 预设回答):
            self.预设回答 = list(预设回答)
            self.调用次数 = 0
            self.收到的消息历史 = []
        async def ainvoke(self, 消息历史):
            self.调用次数 += 1
            self.收到的消息历史.append(list(消息历史))
            return self.预设回答.pop(0)
    模型 = 假模型([
        AIMessage(content="",tool_calls=[{
    "name": "list_questions",
    "args": {"topic": "RAG"},
    "id": "call_list_001",
    "type": "tool_call"
            }
        ]
    ),AIMessage(content="",tool_calls=[{
    "name": "get_question",
    "args": {"question_id": 8},
    "id": "call_get_002",
    "type": "tool_call"
}]),AIMessage(content="这是第8题的详细解析。",tool_calls=[])
    ])
    def 假查题列表(topic):
        return [{
            "question_id": 8,
            "question":"什么是向量检索?",
            "topic":topic
        }]
    def 假查单题(question_id):
        return [{
            "question_id": question_id,
            "question":"什么是向量检索？",
            "answer":"通过向量相似度进行检索。"
        }]
    结果 = 执行工具循环(模型,"先查询RAG错题，再打开第8题", 关于工具调用的模型.分派工具, "test_跨轮工具", {})
    assert 结果 == "这是第8题的详细解析。"
    assert 模型.调用次数 == 3
    第二轮历史 = 模型.收到的消息历史[1]
    第三轮历史 = 模型.收到的消息历史[2]

    assert len(第二轮历史) == 3
    assert len(第三轮历史) == 5

    assert 第二轮历史[2].tool_call_id == "call_list_001"
    assert 第三轮历史[4].tool_call_id == "call_get_002"
@pytest.mark.parametrize(
    "请求,预期错误",
    [
        (
            {
                "name": "delete_question",
                "args": {},
                "id": "call_delete_001"
            },
            "不支持这个工具"
        ),
        (
            {
                "name": "get_question",
                "args": {"question_id": "8"},
                "id": "call_get_002"
            },
            "题号不是整数"
        ),
        (
            {
                "name": "list_questions",
                "args": {"topic": " "},
                "id": "call_list_003"
            },
            "知识点不能为空"
        )
    ]
)
def test_非法请求不执行业务函数(monkeypatch, 请求, 预期错误):
    会话历史存储 = {}
    调用记录 = []

    def 假查题(题号):
        调用记录.append("get_question")
        return {}

    def 假查题列表(topic):
        调用记录.append("list_questions")
        return []
    monkeypatch.setattr(
        关于工具调用的模型,
        "get_question",
        假查题
    )
    monkeypatch.setattr(
        关于工具调用的模型,
        "list_questions",
        假查题列表
    )
    结果 = 关于工具调用的模型.分派工具(请求)

    assert 结果.tool_call_id == 请求["id"]

    assert json.loads(结果.content) == {
        "error": 预期错误
    }

    assert 调用记录 == []
@pytest.mark.parametrize(
    "工具请求列表",
    [
        [
            {
                "name": "get_question",
                "args": {"question_id": 8},
                "id": ""
            }
        ],
        [
            {
                "name": "get_question",
                "args": {"question_id": 5},
                "id": "call_001"
            },
            {
                "name": "get_question",
                "args": {"question_id": 8},
                "id": "call_001"
            }
        ]
    ]
)
def test_无效call_id不执行分派(工具请求列表):
    class 假模型:
        async def ainvoke(self, 消息历史):
            return AIMessage(
                content="",
                tool_calls=工具请求列表
            )
    分派记录 = []
    def 假分派工具(请求):
        分派记录.append(请求)
    with pytest.raises(ValueError):
        执行工具循环(
            假模型(),
            "查询错题",
            假分派工具, "test_无效call_id", {}
        )
    assert 分派记录 == []
def test_工具预算_刚好达到上限():
    class 假模型:
        def __init__(self,预设回答):
            self.预设回答 = list(预设回答)
            self.调用次数 = 0
        async def ainvoke(self,消息历史):
            self.调用次数 += 1
            return self.预设回答.pop(0)
    模型 = 假模型([AIMessage(content="",tool_calls=[{
        "name":"get_question",
        "args": {"question_id": 5},
        "id":"call_001",
        "type": "tool_call"
    },{"name":"get_question",
       "args": {"question_id": 8},
       "id":"call_002",
       "type": "tool_call"
              }]),AIMessage(content="", tool_calls=[
            {
                "name": "list_questions",
                "args": {"topic": "RAG"},
                "id": "call_003",
                "type": "tool_call"
            }
        ]),AIMessage(content="查询完成")])
    分派记录 = []
    def 假分派工具(请求):
        分派记录.append(请求["id"])
        return ToolMessage(
            content="查询成功",
        tool_call_id=请求["id"])
    结果 = 执行工具循环(模型,"查询错题",假分派工具, "test_工具预算_刚好达到上限", {})
    assert 结果 =="查询完成"
    assert 模型.调用次数 ==3
    assert len(分派记录)==3
    assert 分派记录 == [
        "call_001",
        "call_002",
        "call_003"
    ]
from langchain_core.messages import AIMessage
def test_同会话连续对话与不同会话隔离():
    class 假模型:
        def __init__(self):
            self.收到的消息历史 = []

        async def ainvoke(self, 消息历史):
            self.收到的消息历史.append(list(消息历史))
            return AIMessage(content="收到")
    模型 = 假模型()
    会话历史存储 = {}
    执行工具循环(
        模型, "A第一次提问", 分派工具,
        "session_A", 会话历史存储
    )
    执行工具循环(
        模型, "B第一次提问", 分派工具,
        "session_B", 会话历史存储
    )
    执行工具循环(
        模型, "A第二次提问", 分派工具,
        "session_A", 会话历史存储
    )
    assert len(模型.收到的消息历史[0]) == 1
    assert len(模型.收到的消息历史[1]) == 1
    assert len(模型.收到的消息历史[2]) == 3
    assert 会话历史存储["session_A"] is not 会话历史存储["session_B"]
    assert 会话历史存储["session_A"][0] == ("human", "A第一次提问")
    assert 会话历史存储["session_A"][2] == ("human", "A第二次提问")
    assert 会话历史存储["session_B"][0] == ("human", "B第一次提问")
def test_近期消息窗口与完整历史分隔():
    class 假模型:
        def __init__(self):
            self.收到的消息历史 = []
        async def ainvoke(self, 消息历史):
            self.收到的消息历史.append(list(消息历史))
            return AIMessage(content="收到")
    模型 = 假模型()
    会话历史存储 = {}
    for 次数 in range(1,7):
        执行工具循环(
                模型,
                f"A第{次数}次提问",
                分派工具,
                "session_A",
                会话历史存储)
    assert [len(历史)for 历史 in 模型.收到的消息历史] == [1,3,5,7,9,9]
    第六次收到的用户问题 = [
            消息[1]
            for 消息 in 模型.收到的消息历史[5]
            if isinstance(消息,tuple) and 消息[0] == "human"
        ]
    assert 第六次收到的用户问题 == [
            "A第2次提问",
            "A第3次提问",
            "A第4次提问",
            "A第5次提问",
            "A第6次提问",
        ]
    assert len(会话历史存储["session_A"]) == 12
    assert 会话历史存储["session_A"][0] == ("human","A第1次提问")
def test_近期窗口保留工具调用和回执():
    class 假模型:
        def __init__(self, 预设回答):
            self.预设回答 = list(预设回答)
            self.收到的消息历史 = []

        async def ainvoke(self, 消息历史):
            self.收到的消息历史.append(list(消息历史))
            return self.预设回答.pop(0)
    工具调用回答 = AIMessage(
        content="",
        tool_calls=[{
            "name": "get_question",
            "args": {"question_id": 5},
            "id": "call_002",
            "type": "tool_call"
        }]
    )
    模型 = 假模型([
        AIMessage(content="第一轮完成"),
        工具调用回答,
        AIMessage(content="第二轮查询完成"),
        AIMessage(content="第三轮完成"),
        AIMessage(content="第四轮完成"),
        AIMessage(content="第五轮完成"),
        AIMessage(content="第六轮完成"),
    ])
    def 假分派工具(工具请求):
        return ToolMessage(
            content="模拟查询结果",
            tool_call_id=工具请求["id"]
        )
    会话历史存储 = {}
    for 次数 in range(1, 7):
        执行工具循环(
            模型,
            f"A第{次数}次提问",
            假分派工具,
            "session_A",
            会话历史存储
        )
    第六次上下文 = 模型.收到的消息历史[6]
    工具请求位置 = next(
        索引
        for 索引, 消息 in enumerate(第六次上下文)
        if isinstance(消息, AIMessage) and 消息.tool_calls
    )
    工具回执位置 = next(
        索引
        for 索引, 消息 in enumerate(第六次上下文)
        if isinstance(消息, ToolMessage)
    )
    工具请求消息 = 第六次上下文[工具请求位置]
    工具回执消息 = 第六次上下文[工具回执位置]
    assert 工具请求消息.tool_calls[0]["id"] == "call_002"
    assert 工具回执消息.tool_call_id == "call_002"
    assert 工具请求位置 < 工具回执位置
    assert len(会话历史存储["session_A"]) == 14












