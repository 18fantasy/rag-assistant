import os
import json
from fastapi import HTTPException
from langchain_core.messages import ToolMessage, AIMessage
from langchain_openai import ChatOpenAI
from question_demo import get_question,list_questions
from openai import APIConnectionError, APIStatusError
import httpx
import time
import asyncio
get_question工具说明 = {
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
list_questions工具说明 = {
    "type": "function",
    "function": {
        "name": "list_questions",
        "description": "根据知识点查询错题列表",
        "parameters": {
            "type": "object",
            "properties": {
                "topic": {
                    "type": "string",
                    "description": "需要查询的知识点"
                }
            },
            "required": ["topic"]
        }
    }
}
def 获取调用编号(工具请求):
    if not isinstance(工具请求, dict):
        raise  ValueError("工具请求格式错误")
    调用编号 = 工具请求.get("id")
    if not isinstance(调用编号,str)or not 调用编号.strip():
        raise ValueError("工具调用缺少有用的call_id")
    return 调用编号
def 分派工具(工具请求):
    调用编号 = 获取调用编号(工具请求)
    工具名称 = 工具请求.get("name")
    参数 = 工具请求.get("args")
    if not 工具名称 or 参数 is None:
        工具消息 = ToolMessage(
            content="参数不完整",
            tool_call_id=调用编号)
        return 工具消息
    if not isinstance(参数,dict):
        工具结果 = {"error":"args不是字典"}
    elif 工具名称 == "get_question":
        if "question_id" not in 参数:
            工具结果 = {"error": "缺少题号"}
        elif type(参数["question_id"])is not int:
            工具结果 = {"error": "题号不是整数"}
        else:
            try:
                工具结果 = get_question(参数["question_id"])
            except HTTPException as e:
                工具结果 = {"error":e.detail}
                print("查题失败：",e.detail)
            except Exception as e:
                print("查询发生意外错误：", repr(e))
                工具结果 = {"error": "工具执行失败"}
    elif 工具名称 == "list_questions":
        if "topic" not in 参数:
            工具结果 = {"error":"缺少知识点"}
        elif not isinstance(参数["topic"],str):
            工具结果 = {"error":"知识点必须是字符串"}
        elif not 参数["topic"].strip():
            工具结果 = {"error":"知识点不能为空"}
        else:
            try:
                工具结果 = list_questions(参数["topic"].strip())
            except Exception as e:
                print("查询发生意外错误", repr(e))
                工具结果 = {"error":"工具执行失败"}
    else:
        工具结果 = {"error":"不支持这个工具"}
    工具消息 = ToolMessage(
            content=json.dumps(工具结果, ensure_ascii=False),
            tool_call_id=调用编号,
    )
    return 工具消息
def 获取消息类型(消息):
    if isinstance(消息, tuple):
        return 消息[0]
    return getattr(消息,"type",None)
def 构建近期上下文(完整消息历史,最大对话轮数):
    if 最大对话轮数 <1:
        raise ValueError("最大对话轮数必须大于0")
    用户消息位置 = [索引 for 索引,消息 in enumerate(完整消息历史)if 获取消息类型(消息)=="human"]
    if len(用户消息位置)<= 最大对话轮数:
        return list(完整消息历史)
    起始位置 = 用户消息位置[-最大对话轮数]
    return list(完整消息历史[起始位置:])
def 检查截止时间(请求截止时间):
    剩余时间 = 请求截止时间 - time.monotonic()
    if 剩余时间 <=0:
        raise TimeoutError("请求超过截止时间")
    return 剩余时间
async def 可靠模型调用(模型客户端,消息历史,请求截止时间):
    最大重试次数 = 2
    for i in range(最大重试次数+1):
        剩余时间 = 检查截止时间(请求截止时间)
        try:
            async with asyncio.timeout(剩余时间):
                回答= await 模型客户端.ainvoke(消息历史)
                本次usage = 回答.usage_metadata
            检查截止时间(请求截止时间)
            if 回答.invalid_tool_calls:
                raise ValueError("存在无效工具调用")
            return 回答
        except (APIConnectionError, APIStatusError) as 异常:
            if isinstance(异常,APIStatusError):
                if 异常.status_code not in (500,502,503,504):
                    raise
            if i == 最大重试次数 :
                raise
            continue
def 累计模型用量(累计usage, 回答):
    累计usage["model_calls"]+=1
    本次Usage = 回答.usage_metadata
    if not isinstance(本次Usage,dict):
        累计usage["Usage_complete"] = False
        return
    字段 = ["input_tokens","output_tokens","total_tokens"]
    for 名称 in 字段:
        数值 = 本次Usage.get(名称)
        if type(数值) is not int or 数值 < 0 :
            累计usage["usage_complete"] = False
            return
    for 名称 in 字段:
        累计usage[名称] += 本次Usage[名称]
async def 执行工具循环(模型客户端, 问题, 工具分派器,session_id,会话历史存储):
    最大请求耗时 = 90.0
    请求截止时间 = time.monotonic() + 最大请求耗时
    消息历史 = 会话历史存储.setdefault(session_id,[])
    历史起点 = len(消息历史)
    消息历史.append(("human", 问题))
    try:
        已使用编号 = set()
        已占用工具轮数 = 0
        已占用工具次数 = 0
        最大工具调用轮数 = 2
        最大工具调用次数 = 3
        最大对话轮数 = 5
        累计Usage = {
            "input_tokens":0,
            "output_tokens":0,
            "total_tokens":0,
            "model_calls":0,
            "usage_complete":True,
        }
        本次上下文 = 构建近期上下文(消息历史, 最大对话轮数)
        回答 = await 可靠模型调用(模型客户端, 本次上下文, 请求截止时间)
        累计模型用量(累计Usage, 回答)
        检查截止时间(请求截止时间)
        消息历史.append(回答)
        while 回答.tool_calls:
            本轮请求数量 = len(回答.tool_calls)
            if 已占用工具轮数 + 1 > 最大工具调用轮数:
                raise ValueError("超过工具调用轮数")
            if 已占用工具次数 + 本轮请求数量 > 最大工具调用次数:
                raise ValueError("超过工具调用次数")
            本轮编号 = [
                获取调用编号(请求)
                for 请求 in 回答.tool_calls
            ]
            本轮已检查编号 = set()
            发现重复 = False
            for 编号 in 本轮编号:
                if 编号 in 已使用编号 or 编号 in 本轮已检查编号:
                    发现重复 = True
                    break
                本轮已检查编号.add(编号)
            if 发现重复:
                raise ValueError("工具调用call_id重复")
            已使用编号.update(本轮已检查编号)
            已占用工具轮数 +=1
            已占用工具次数 += 本轮请求数量
            工具消息列表 = []
            for 工具请求 in 回答.tool_calls:
                检查截止时间(请求截止时间)
                工具使用 = 工具分派器(工具请求)
                检查截止时间(请求截止时间)
                工具消息列表.append(工具使用)
            消息历史.extend(工具消息列表)
            本次上下文 = 构建近期上下文(消息历史,最大对话轮数)
            回答 =await 可靠模型调用(模型客户端, 本次上下文,请求截止时间)
            累计模型用量(累计Usage,回答)
            检查截止时间(请求截止时间)
            消息历史.append(回答)
        检查截止时间(请求截止时间)
        return {
            "answer":回答.content,
            "usage": dict(累计Usage)
        }
    except Exception as 异常:
        del 消息历史[历史起点:]
        消息历史.append(("human",问题))
        if isinstance(异常,TimeoutError):
            提示 = "本次请求超时，未能完成"
        else:
            提示 = "本次请求失败，未能完成"
        消息历史.append(AIMessage(content=提示))
        raise
async def main():
    模型 = ChatOpenAI(
        model="glm-4-flash",
        base_url="https://open.bigmodel.cn/api/paas/v4",
        api_key=os.environ["ZHIPU_API_KEY"],
        max_retries=0,
        timeout = httpx.Timeout(connect=5,
        read=60.0,
        write=10.0,
        pool = 5.0
        )
    )
    带工具的模型 = 模型.bind_tools([get_question工具说明,list_questions工具说明])
    会话历史存储 = {}
    while True:
        session_id = input("请输入你的id：").strip()
        if session_id.lower() == "q":
            break
        if not session_id:
            print("会话id不能为空")
            continue
        问题= input("请输入你想做的错题：")
        if 问题.strip().lower() == "q":
            break
        try:
            最终回答 = await 执行工具循环(
                带工具的模型,
                问题,
                分派工具,
                session_id,
                会话历史存储
            )
            print("模型最终回答：", 最终回答["answer"])
            用量 = 最终回答["usage"]
            print("本次请求模型调用次数：", 用量["model_calls"])
            print("累计输入 Token：", 用量["input_tokens"])
            print("累计输出 Token：", 用量["output_tokens"])
            print("累计总 Token：", 用量["total_tokens"])
            print("Usage 是否完整：", 用量["usage_complete"])
        except TimeoutError:
            print("本次请求超时，请重新提问")
        except (APIConnectionError, APIStatusError, ValueError) as 异常:
            print("本次请求失败：", type(异常).__name__)
if __name__ == "__main__":
    asyncio.run(main())




