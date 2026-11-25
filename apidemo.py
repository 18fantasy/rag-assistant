from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel,Field
from 问答 import 检索RRF as 检索, 问模型
app = FastAPI()
网页路径 = Path(__file__).with_name("index.html")


class AskRequest(BaseModel):
    question: str = Field(min_length=1)


@app.get("/", include_in_schema=False)
def 首页():
    return FileResponse(网页路径, media_type="text/html")


@app.post("/ask")
def ask(body: AskRequest):
    问题 = body.question
    top = 检索(问题)
    if not top:
        return {"answer": f"材料里没有", "sources": []}
    答案 = 问模型(问题, top)
    if 答案.strip() in {"材料里没有", "材料里没有。"}:
        return {"answer": "材料里没有。", "sources": []}
    表 = []
    for i,(分, 块) in enumerate(top,1):
        表.append({"id":i, "file": 块["file"], "text": 块["text"]})
    return {"answer": 答案, "sources": 表}
