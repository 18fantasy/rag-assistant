from fastapi import FastAPI, HTTPException
错题表 = [
    {"id": 5, "content": "路径参数写在 URL 的哪里？", "topic": "FastAPI"},
    {"id": 8, "content": "什么是向量检索？", "topic": "RAG"},
]

app = FastAPI()

@app.get("/question/{question_id}")
def get_question(question_id: int):
        for 错题 in 错题表:
            if 错题["id"] == question_id:
                return 错题
        raise HTTPException(status_code=404,detail = "没有找到这道错题")
@app.get("/questions")
def list_questions(topic: str):
    结果 = []
    for 错题 in 错题表:
        if 错题["topic"] == topic:
            结果.append(错题)
    return 结果