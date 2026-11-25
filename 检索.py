import importlib.util
import logging
import math
import os
import json
import requests
这里 = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(这里, ".model-cache"))
向量路径 = os.path.join(这里, "本地向量.json")
全部向量 = None
模型 = None
def 加载模型():
    global 模型
    if 模型 is None:
        from sentence_transformers import SentenceTransformer
        模型 = SentenceTransformer("BAAI/bge-small-zh-v1.5", device="cpu", local_files_only=True)
    return 模型

spec = importlib.util.spec_from_file_location(
    "三号", os.path.join(这里, "项目三号.py"))
三号 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(三号)
索引路径 = os.path.join(这里, "索引.json")
if os.path.exists(索引路径):
    with open(索引路径, "r", encoding="utf-8") as f:
        全部块 = json.load(f)
        print(f"从落盘索引载入{len(全部块)}块")
else:
    全部块 = 三号.建索引(三号.根目录)[0]
    with open(索引路径, "w", encoding="utf-8") as f:
        json.dump(全部块, f, ensure_ascii=False)
    print(f"重建索引{len(全部块)}块，已落盘")
def 加载向量():
    global 全部向量
    if 全部向量 is None:
        import hashlib
        with open(索引路径, "rb") as f:
            当前摘要 = hashlib.sha256(f.read()).hexdigest()
        with open(向量路径, "r", encoding="utf-8") as f:
            数据 = json.load(f)
        if 数据["模型"] != "BAAI/bge-small-zh-v1.5" or 数据["索引摘要"] != 当前摘要 or len(数据["向量"]) != len(全部块):
            raise RuntimeError("本地向量与索引不匹配，请重新运行本地向量构建.py")
        全部向量 = 数据["向量"]
        print(f"从本地向量载入{len(全部向量)}个")
    return 全部向量
def 问题向量(问题):
    return 加载模型().encode("为这个句子生成表示以用于检索相关文章：" + 问题, normalize_embeddings=True).tolist()
def 余弦(a, b):
    点积 = sum(x*y for x, y in zip(a, b))
    模a = sum(x*x for x in a) ** 0.5
    模b = sum(x*x for x in b) ** 0.5
    return 点积 / (模a * 模b)
def 向量打分(问题):
    向量 = 加载向量()
    q = 问题向量(问题)
    return [余弦(q, v) for v in 向量]
停用 = {"多少", "一共", "什么", "怎么", "是哪", "哪些", "这个", "可以", "如何", "为什", "么算", "计怎"}
def 切片段(问题):
    return [问题[i:i+2] for i in range(len(问题) - 1) if 问题[i:i+2] not in 停用]
def 建权重(片段s):
    权重 = {}
    for 片 in 片段s:
        df = sum(1 for 块 in 全部块 if 片 in 块["text"])
        if df ==0:
            continue
        权重[片] = math.log(len(全部块) / (1 + df))
    return 权重
def 字面打分(问题):
    片段s = 切片段(问题)
    权重 = 建权重(set(片段s))
    表 = []
    for 块 in 全部块:
        分 = sum(权重[片] for 片 in 片段s if 片 in 块["text"])
        表.append((分, 块))
    return 表
def 取前几块(表, k):
    if k <= 0:
        return []
    表 = sorted(表, key=lambda x: x[0], reverse=True)
    结果, 见过 = [], set()
    for 分, 块 in 表:
        键 = (块["file"], 块["idx"])
        if 键 in 见过:
            continue
        见过.add(键)
        结果.append((分, 块))
        if len(结果) == k:
            break
    return 结果


def 检索(问题, k=3):
    return 取前几块(字面打分(问题), k)


def 检索混合(问题, k=3,字面权重 = 0.5):
    字面表 = 字面打分(问题)
    向量分 = 向量打分(问题)
    最大字面 = max(s for s, 块 in 字面表)
    表 = []
    for i, (字面s, 块) in enumerate(字面表):
        字面归一 = 字面s / 最大字面 if 最大字面 > 0 else 0
        向量归一 = (向量分[i] + 1) / 2
        总分 = 字面权重 * 字面归一 + (1 - 字面权重) * 向量归一
        表.append((总分, 块))
    return 取前几块(表, k)


def 检索RRF(问题, k=3):
    if k <= 0 or not 全部块:
        return []

    深度 = max(40, k)
    字面榜 = 检索(问题, k=深度)
    try:
        向量表 = zip(向量打分(问题), 全部块, strict=True)
        向量榜 = 取前几块(向量表, 深度)
    except (OSError, ImportError, RuntimeError, ValueError, KeyError, ArithmeticError) as 错误:
        logging.getLogger(__name__).warning("本地向量检索失败，使用字面检索：%s", 错误)
        return 字面榜[:k]

    融合 = {}
    for 榜 in (字面榜, 向量榜):
        for 名次, (_, 块) in enumerate(榜, 1):
            键 = (块["file"], 块["idx"])
            已有分 = 融合[键][0] if 键 in 融合 else 0.0
            融合[键] = (已有分 + 1 / (60 + 名次), 块)
    return 取前几块(融合.values(), k)


if __name__ == "__main__":
    for 问题 in ["三号切块一共多少块？块长多少？", "记账本的月度统计怎么算"]:
        print(f"\n=== {问题} ===")
        for 分, 块 in 检索混合(问题):
            print(f'{分:7.2f}  {块["file"]} 第 {块["idx"]+1} 块')
            print("      ", 块["text"][:60].replace("\n", " "))
