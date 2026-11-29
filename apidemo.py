from pathlib import Path
import re

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator
from requests.exceptions import RequestException, Timeout
from 问答 import 检索RRF as 检索, 问模型
app = FastAPI()
网页路径 = Path(__file__).with_name("index.html")
无材料 = "材料里没有。"
拒答措辞 = {"材料里没有", "材料中没有提到这个问题", "材料里没有提到这个问题"}


class AskRequest(BaseModel):
    question: str = Field(min_length=1)

    @field_validator("question", mode="before")
    @classmethod
    def 整理问题(cls, 问题):
        return 问题.strip() if isinstance(问题, str) else 问题


@app.get("/", include_in_schema=False)
def 首页():
    return FileResponse(网页路径, media_type="text/html")


@app.post("/ask")
def ask(body: AskRequest):
    问题 = body.question
    top = 检索(问题)
    if not top:
        return {"answer": 无材料, "sources": []}
    try:
        答案 = 问模型(问题, top)
    except Timeout as 错误:
        raise HTTPException(status_code=504, detail="模型回答超时。") from 错误
    except (RequestException, RuntimeError) as 错误:
        raise HTTPException(status_code=502, detail="暂时无法取得模型回答。") from 错误

    if 答案.strip().rstrip("。.!！") in 拒答措辞:
        return {"answer": 无材料, "sources": []}
    有效编号 = {str(i) for i in range(1, len(top) + 1)}
    引用编号 = set(re.findall(r"\[([0-9]+)\]", 答案))
    if 引用编号 - 有效编号:
        raise HTTPException(status_code=502, detail="模型返回了无效的出处编号。")
    表 = [{"id": i, "file": 块["file"], "text": 块["text"]} for i, (_, 块) in enumerate(top, 1)]
    return {"answer": 答案, "sources": 表}
