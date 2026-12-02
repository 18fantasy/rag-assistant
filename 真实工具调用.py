import os
import json
from http.client import HTTPException
from langchain_core.messages import ToolMessage
from langchain_openai import ChatOpenAI
from question_demo import get_question
模型 = ChatOpenAI(
    model="glm-4-flash",
    base_url="https://open.bigmodel.cn/api/paas/v4",
    api_key=os.environ["ZHIPU_API_KEY"],
)

工具说明 = {
    "type": "function",
    "function":{
        "name":"get_question",
        "description": "根据题号查询错题",
    "parameters": {
        "type":"object",
        "properties":{
            "question_id":{
                "type": "integer",
                "description":"要查询的错题题号"
                }
            },
        "required":["question_id"]
        }
    }
}
带工具的模型 = 模型.bind_tools([工具说明])
问题 = input("请输入你想查询的错题:")
回答 = 带工具的模型.invoke(问题)

print("模型提出的工具请求：", 回答.tool_calls)
print("模型的普通回答：", 回答.content)

if not 回答.tool_calls:
    print("模型没有提出工具请求")
elif len(回答.tool_calls) > 1:
    print("收到多个工具请求,当前示范暂不执行")
else:
    工具请求 = 回答.tool_calls[0]
    工具名称 = 工具请求["name"]
    参数 = 工具请求["name"]
    参数 = 工具请求["args"]
    题号 = 参数.get("question_id")

    if 工具名称!="get_question":
        print("不支持这个工具：",工具名称)
    elif type(题号) is not int :
        print("题号缺失或不是整数")
    else:
        try:
            工具结果 = get_question(题号)
        except HTTPException as e:
            print("查题失败：",e.detail)
        else:
            print("程序查到：", 工具结果)
            工具消息 = ToolMessage(
                content=json.dumps(工具结果, ensure_ascii=False),
                tool_call_id=工具请求["id"],
            )

            对话 = [
                ("human",问题),
                回答,
                工具消息,
            ]
            print("发给模型的工具内容：", 工具消息.content)
            最终回答 = 带工具的模型.invoke(对话)
            print("模型回答：",最终回答.content)
            print("再次提出的工具请求：",最终回答.tool_calls)





