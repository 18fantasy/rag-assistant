from functools import lru_cache
import hashlib
import importlib.util
import logging
import math
import os
import re
import json
import requests
这里 = os.path.dirname(os.path.abspath(__file__))
os.environ.setdefault("HF_HOME", os.path.join(这里, ".model-cache"))
向量路径 = os.path.join(这里, "本地向量.json")
嵌入模型 = "BAAI/bge-small-zh-v1.5"
模型 = None
def 加载模型():
    global 模型
    if 模型 is None:
        from sentence_transformers import SentenceTransformer
        模型 = SentenceTransformer(嵌入模型, device="cpu", local_files_only=True)
    return 模型

spec = importlib.util.spec_from_file_location(
    "三号", os.path.join(这里, "项目三号.py"))
三号 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(三号)
索引路径 = os.path.join(这里, "索引.json")
if os.path.exists(索引路径):
    with open(索引路径, "rb") as f:
        索引原始字节 = f.read()
    全部块 = json.loads(索引原始字节)
    print(f"从落盘索引载入{len(全部块)}块")
else:
    全部块 = 三号.建索引(三号.根目录)[0]
    with open(索引路径, "w", encoding="utf-8") as f:
        json.dump(全部块, f, ensure_ascii=False)
    with open(索引路径, "rb") as f:
        索引原始字节 = f.read()
    print(f"重建索引{len(全部块)}块，已落盘")


def 索引指纹(块列表):
    内容 = json.dumps(
        块列表,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(内容.encode("utf-8")).hexdigest()


def 向量指纹(向量):
    内容 = json.dumps(向量, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(内容.encode("utf-8")).hexdigest()


@lru_cache(maxsize=1)
def 加载向量():
    try:
        with open(向量路径, "r", encoding="utf-8") as f:
            数据 = json.load(f)
    except (OSError, ValueError) as 错误:
        raise RuntimeError("无法读取本地向量.json，请运行本地向量构建.py") from 错误
    if not isinstance(数据, dict):
        raise RuntimeError("本地向量文件格式有误，请重新运行本地向量构建.py")

    if "索引指纹" in 数据:
        匹配 = 数据["索引指纹"] == 索引指纹(全部块)
    else:
        # 兼容仍保存原始文件摘要的旧向量文件。
        匹配 = 数据.get("索引摘要") == hashlib.sha256(索引原始字节).hexdigest()
    if not 匹配:
        raise RuntimeError("本地向量与当前索引不匹配，请重新运行本地向量构建.py")
    if 数据.get("模型") != 嵌入模型:
        raise RuntimeError("向量模型不匹配，请重新运行本地向量构建.py")
    向量 = 数据.get("向量")
    if not isinstance(向量, list) or len(向量) != len(全部块):
        raise RuntimeError("向量数量与当前索引不匹配，请重新运行本地向量构建.py")

    if "向量指纹" in 数据 and 数据["向量指纹"] != 向量指纹(向量):
        raise RuntimeError("本地向量内容或顺序有变化，请重新运行本地向量构建.py")
    print(f"从本地向量载入{len(向量)}个")
    return 向量


def 问题向量(问题):
    return 加载模型().encode("为这个句子生成表示以用于检索相关文章：" + 问题, normalize_embeddings=True).tolist()
def 余弦(a, b):
    点积 = sum(x*y for x, y in zip(a, b, strict=True))
    模a = sum(x*x for x in a) ** 0.5
    模b = sum(x*x for x in b) ** 0.5
    相似度 = 点积 / (模a * 模b)
    if not math.isfinite(相似度):
        raise ValueError("向量相似度无效")
    return 相似度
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
        权重[片] = math.log((len(全部块) + 2) / (1 + df))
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
    return 取前几块((项 for 项 in 字面打分(问题) if 项[0] > 0), k)


def 检索混合(问题, k=3,字面权重 = 0.5):
    if k <= 0 or not 全部块:
        return []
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


def 匹配README(问题):
    查询 = 问题.replace("\\", "/").casefold()
    if not re.search(r"(?<![a-z0-9_.-])readme(?:\.md)?(?![a-z0-9_.-])", 查询):
        return set()

    路径表 = {}
    for 块 in 全部块:
        原路径 = 块["file"]
        路径 = 原路径.replace("\\", "/").casefold()
        if 路径 == "readme.md" or 路径.endswith("/readme.md"):
            路径表.setdefault(路径, set()).add(原路径)

    def 点名(名称):
        return re.search(r"(?<![a-z0-9_.-])" + re.escape(名称) + r"(?![a-z0-9_.-])", 查询)

    具体路径 = [
        路径 for 路径 in 路径表
        if "/" in 路径 and re.search(
            r"(?<![a-z0-9_./-])" + re.escape(路径) + r"(?![a-z0-9_./-])", 查询
        )
    ]
    匹配 = 具体路径 or [
        路径 for 路径 in 路径表 if "/" in 路径 and 点名(路径.split("/")[-2])
    ]
    if len(匹配) == 1:
        return 路径表[匹配[0]]
    if not 匹配:
        if "根目录" in 查询 or re.search(r"(?<![a-z0-9_./-])\./readme(?:\.md)?(?![a-z0-9_./-])", 查询):
            return 路径表.get("readme.md", set())
        if len(路径表) == 1:
            return next(iter(路径表.values()))
    return set()


def 融合RRF(字面榜, 向量榜, k):
    融合 = {}
    for 榜 in (字面榜, 向量榜):
        for 名次, (_, 块) in enumerate(榜, 1):
            键 = (块["file"], 块["idx"])
            已有分 = 融合[键][0] if 键 in 融合 else 0.0
            融合[键] = (已有分 + 1 / (60 + 名次), 块)
    return 取前几块(融合.values(), k)


def 检索RRF(问题, k=3, *, 候选深度=40):
    if k <= 0 or not 全部块:
        return []

    深度 = max(候选深度, k)
    指定文件 = 匹配README(问题)
    字面表 = [项 for 项 in 字面打分(问题) if 项[0] > 0]
    字面榜 = 取前几块(字面表, 深度)
    文件字面榜 = 取前几块((项 for 项 in 字面表 if 项[1]["file"] in 指定文件), 深度) if 指定文件 else []
    try:
        向量表 = list(zip(向量打分(问题), 全部块, strict=True))
        向量榜 = 取前几块(向量表, 深度)
    except (OSError, ImportError, RuntimeError, ValueError, KeyError, TypeError, ArithmeticError) as 错误:
        logging.getLogger(__name__).warning("本地向量检索失败，使用字面检索：%s", 错误)
        文件榜, 全库榜 = 文件字面榜, 字面榜
    else:
        文件向量榜 = 取前几块((项 for 项 in 向量表 if 项[1]["file"] in 指定文件), 深度) if 指定文件 else []
        文件榜 = 融合RRF(文件字面榜, 文件向量榜, k)
        全库榜 = 融合RRF(字面榜, 向量榜, k)

    return (文件榜 + [项 for 项 in 全库榜 if 项[1]["file"] not in 指定文件])[:k]


if __name__ == "__main__":
    for 问题 in ["三号切块一共多少块？块长多少？", "记账本的月度统计怎么算"]:
        print(f"\n=== {问题} ===")
        for 分, 块 in 检索混合(问题):
            print(f'{分:7.2f}  {块["file"]} 第 {块["idx"]+1} 块')
            print("      ", 块["text"][:60].replace("\n", " "))
