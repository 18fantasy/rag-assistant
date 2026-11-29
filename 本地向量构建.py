import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from 项目三号 import 建索引, 根目录


目录 = Path(__file__).resolve().parent


def 保存结果(索引, 向量文件, 块, 结果, 刷新索引):
    with TemporaryDirectory(prefix=".rag-build-", dir=索引.parent) as 临时:
        临时目录 = Path(临时)
        新向量 = 临时目录 / 向量文件.name
        with 新向量.open("w", encoding="utf-8") as 文件:
            json.dump(结果, 文件, ensure_ascii=False, allow_nan=False)

        if not 刷新索引:
            新向量.replace(向量文件)
            return

        新索引 = 临时目录 / 索引.name
        with 新索引.open("w", encoding="utf-8") as 文件:
            json.dump(块, 文件, ensure_ascii=False)
        旧索引 = 临时目录 / "旧索引.json"
        if 索引.exists():
            旧索引.write_bytes(索引.read_bytes())

        新索引.replace(索引)
        try:
            新向量.replace(向量文件)
        except BaseException:
            if 旧索引.exists():
                旧索引.replace(索引)
            else:
                索引.unlink()
            raise


def 构建(刷新索引):
    索引 = 目录 / "索引.json"
    向量文件 = 目录 / "本地向量.json"
    if 刷新索引:
        块, 文件数, 跳过数 = 建索引(根目录)
        print(f"扫描 {文件数} 份 Markdown，跳过 {跳过数} 份。", flush=True)
    else:
        块 = json.loads(索引.read_bytes())
    if not 块:
        raise SystemExit("索引为空")

    os.environ.setdefault("HF_HOME", str(目录 / ".model-cache"))
    from sentence_transformers import SentenceTransformer
    from 检索 import 嵌入模型, 向量指纹, 索引指纹

    print(f"加载 {len(块)} 块，开始生成本地向量。", flush=True)
    模型 = SentenceTransformer(嵌入模型, device="cpu")
    向量 = 模型.encode(
        [项["text"] for 项 in 块], batch_size=32,
        normalize_embeddings=True, show_progress_bar=True,
    ).tolist()
    if len(向量) != len(块):
        raise RuntimeError("Embedding 返回的向量数量与输入数量不符")
    结果 = {
        "模型": 嵌入模型,
        "索引指纹": 索引指纹(块),
        "向量指纹": 向量指纹(向量),
        "向量": 向量,
    }
    保存结果(索引, 向量文件, 块, 结果, 刷新索引)
    print(f"完成：{len(向量)} 个向量", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="生成本地向量，并可从 Markdown 刷新索引。")
    parser.add_argument("--refresh-index", action="store_true", help="先从 Markdown 重新切块，再生成与其配套的向量")
    参数 = parser.parse_args()
    锁 = 目录 / ".rag-build.lock"
    try:
        with 锁.open("x", encoding="utf-8") as 文件:
            文件.write(str(os.getpid()))
    except FileExistsError:
        parser.error("已有构建正在执行。若上次强制退出，请确认构建进程结束后移除 .rag-build.lock。")
    try:
        构建(参数.refresh_index)
    finally:
        锁.unlink(missing_ok=True)
