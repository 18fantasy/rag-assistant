import hashlib
import json
import os
from pathlib import Path
目录 = Path(__file__).resolve().parent
os.environ.setdefault("HF_HOME", str(目录 / ".model-cache"))
from sentence_transformers import SentenceTransformer
索引 = 目录 / "索引.json"
原始 = 索引.read_bytes()
块 = json.loads(原始)
print(f"加载 {len(块)} 块，开始生成本地向量。", flush=True)
模型 = SentenceTransformer("BAAI/bge-small-zh-v1.5", device="cpu")
向量 = 模型.encode([项["text"] for 项 in 块], batch_size=32,
                 normalize_embeddings=True, show_progress_bar=True).tolist()
结果 = {"模型": "BAAI/bge-small-zh-v1.5", "索引摘要": hashlib.sha256(原始).hexdigest(), "向量": 向量}
临时 = 目录 / "本地向量.json.tmp"
with 临时.open("w", encoding="utf-8") as f:
    json.dump(结果, f, ensure_ascii=False)
os.replace(临时, 目录 / "本地向量.json")
print(f"完成：{len(向量)} 个向量", flush=True)
