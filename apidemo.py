from fastapi import FastAPI
from pydantic import BaseModel,Field
from 问答 import 检索,问模型
app = FastAPI()


class AskRequest(BaseModel):
    question: str = Field(min_length=1)


@app.post("/ask")
def ask(body: AskRequest):
    问题 = body.question
    top = 检索(问题)
    if not top:
        return {"answer": f"材料里没有", "sources": []}
    答案 = 问模型(问题, top)
    表 = []
    for i,(分, 块) in enumerate(top,1):
        表.append({"id":i, "file": 块["file"], "text": 块["text"]})
    return {"answer": 答案, "sources": 表}