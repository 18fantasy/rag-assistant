import argparse
import importlib
import json
import sys
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch


月度题 = "记账本的月度统计怎么算的"
占比原文 = ("review3/题目.md", "分母是总花费")
默认题目 = [
    (月度题, *占比原文),
    ("关于" + 月度题, *占比原文),
    ("开销统计练习里，一种支付方式的开销占比怎么算？", *占比原文),
    ("在那道开销统计练习中，微信花的钱占全部开销多少，该怎么算？", *占比原文),
    ("按 money-ledger 的 README，只查看 2026 年 9 月的账单，命令怎么写？",
     "money-ledger/README.md", "python ledger.py --month 2026-09"),
]


def 块编号(块):
    return 块["file"], 块["idx"]


def 证据匹配(块, 文件, 原文):
    路径 = 块["file"].replace("\\", "/").casefold()
    文件 = 文件.replace("\\", "/").casefold()
    return (路径 == 文件 or 路径.endswith("/" + 文件)) and 原文 in 块["text"]


def 拆题(题):
    if len(题) == 3:
        问题, 文件, 原文 = 题
        return 问题, [(文件, 原文)]
    问题, 证据列表 = 题
    return 问题, 证据列表


def 校验题目(题目):
    if not isinstance(题目, list) or not 题目:
        raise ValueError("题目 JSON 必须是非空数组。")
    for 序号, 题 in enumerate(题目, 1):
        if isinstance(题, list) and len(题) in (2, 3):
            问题, 证据列表 = 拆题(题)
            if (
                isinstance(问题, str) and 问题.strip()
                and isinstance(证据列表, list) and 证据列表
                and all(
                    isinstance(证据, (list, tuple)) and len(证据) == 2
                    and all(isinstance(字段, str) and 字段.strip() for 字段 in 证据)
                    for 证据 in 证据列表
                )
            ):
                continue
        raise ValueError(f"第 {序号} 题格式有误，应为 [问题, 文件, 原文] 或 [问题, [[文件, 原文], …]]。")


def 倒数排名融合(字面榜, 向量榜, 常数=60):
    候选 = {}
    分数 = defaultdict(float)
    for 榜单 in (字面榜, 向量榜):
        for 名次, (_, 块) in enumerate(榜单, 1):
            编号 = 块编号(块)
            候选[编号] = 块
            分数[编号] += 1 / (常数 + 名次)
    return sorted(((分数[编号], 块) for 编号, 块 in 候选.items()), reverse=True,
                  key=lambda 项: 项[0])


def 精排多个榜单(模型, 问题, 榜单列表):
    # 同一个问题下，多份榜单共用每个块的精排分。
    候选 = {块编号(块): 块 for 榜单 in 榜单列表 for _, 块 in 榜单}
    if not 候选:
        return 榜单列表
    pairs = [(问题, 块["text"]) for 块 in 候选.values()]
    分数 = 模型.predict(pairs, batch_size=8, show_progress_bar=False)
    按块分数 = dict(zip(候选, 分数, strict=True))
    return [
        sorted(榜单, key=lambda 项: 按块分数[块编号(项[1])], reverse=True)
        for 榜单 in 榜单列表
    ]


def 方案榜单(检索, 问题, 深度列表, 模型):
    最大深度 = max(深度列表)
    字面榜 = 检索.检索(问题, k=最大深度)
    向量分 = 检索.向量打分(问题)
    排序 = sorted(zip(向量分, 检索.全部块, strict=True), key=lambda 项: 项[0], reverse=True)
    不重复 = {}
    for 分, 块 in 排序:
        不重复.setdefault(块编号(块), (分, 块))
        if len(不重复) == 最大深度:
            break
    向量榜 = list(不重复.values())
    with patch.object(检索, "向量打分", return_value=向量分):
        混合榜 = 检索.检索混合(问题, k=最大深度)

    榜单 = {"字面": 字面榜, "向量": 向量榜}
    精排输入 = {}
    for 深度 in 深度列表:
        混合 = 混合榜[:深度]
        RRF = 倒数排名融合(字面榜[:深度], 向量榜[:深度])[:深度]
        榜单[f"归一混合@{深度}"] = 混合
        榜单[f"RRF@{深度}"] = RRF
        with patch.object(检索, "向量打分", return_value=向量分):
            榜单[f"RRF@{深度} + README 路径召回"] = (
                检索.检索RRF(问题, k=深度, 候选深度=深度)
            )
        精排输入[f"归一混合+精排@{深度}"] = 混合
        精排输入[f"RRF+精排@{深度}"] = RRF
    if 模型 is not None:
        排好 = 精排多个榜单(模型, 问题, list(精排输入.values()))
        榜单.update(zip(精排输入, 排好, strict=True))
    return 榜单


def 运行对照(检索, 题目, 深度列表, 模型):
    候选命中数 = defaultdict(int)
    前三命中数 = defaultdict(int)
    已评测 = 0
    失败 = 0
    for 题 in 题目:
        问题, 证据列表 = 拆题(题)
        print(f"\n{问题}")
        标准块 = {
            块编号(块) for 块 in 检索.全部块
            if any(证据匹配(块, 文件, 原文) for 文件, 原文 in 证据列表)
        }
        if not 标准块:
            print("  跳过：索引里没有匹配本题任一证据的块。")
            continue
        try:
            榜单列表 = 方案榜单(检索, 问题, 深度列表, 模型)
        except Exception as 错误:
            print(f"  失败：{type(错误).__name__}: {错误}")
            失败 += 1
            continue

        已评测 += 1
        for 方案, 榜单 in 榜单列表.items():
            名次 = next((i for i, (_, 块) in enumerate(榜单, 1) if 块编号(块) in 标准块), None)
            候选命中数[方案] += 名次 is not None
            前三命中数[方案] += 名次 is not None and 名次 <= 3
            排名 = f"第 {名次}" if 名次 is not None else f"未进入候选（{len(榜单)} 块）"
            print(f"  {方案}  {排名}")
    if 已评测:
        print("\n按题统计（每题至少命中一块标准证据，仅计成功评测的题）")
        print("| 方案 | 候选召回命中率 | 前三命中率 |")
        print("|---|---:|---:|")
        for 方案, 候选数 in 候选命中数.items():
            显示方案 = 方案 if "@" in 方案 else f"{方案}@{max(深度列表)}"
            前三数 = 前三命中数[方案]
            print(f"| {显示方案} | {候选数}/{已评测}（{候选数 / 已评测:.1%}）"
                  f" | {前三数}/{已评测}（{前三数 / 已评测:.1%}） |")
    print(f"评测成功 {已评测} 题，失败 {失败} 题，缺标准原文 {len(题目) - 已评测 - 失败} 题。")
    return int(已评测 != len(题目))


def main():
    parser = argparse.ArgumentParser(description="对照 RAG 的证据排名，只调用 Embedding 和可选的本地精排。")
    parser.add_argument("--project", type=Path, default=Path.cwd(), help="包含检索.py和索引.json的项目目录")
    parser.add_argument("--depths", nargs="+", type=int, default=[20, 40], help="逐组比较的候选深度")
    parser.add_argument("--reranker", help="精排模型名或本地模型目录。留空只跑精排前的方案。")
    parser.add_argument("--cases", type=Path, help="自定义 JSON，每题为 [问题, 文件, 原文] 或 [问题, [[文件, 原文], …]]")
    args = parser.parse_args()
    深度 = sorted(set(args.depths))
    if min(深度) < 3:
        parser.error("--depths 的值至少为 3。")

    项目 = args.project.resolve()
    for 文件 in ("检索.py", "索引.json", "本地向量.json"):
        if not (项目 / 文件).is_file():
            parser.error(f"缺少 {项目 / 文件}，请确认 --project 指向包含索引和向量文件的目录。")

    题目 = 默认题目
    if args.cases:
        try:
            题目 = json.loads(args.cases.read_text(encoding="utf-8-sig"))
            校验题目(题目)
        except (OSError, ValueError) as 错误:
            parser.error(f"无法读取题目：{错误}")

    sys.dont_write_bytecode = True
    sys.path.insert(0, str(项目))
    try:
        检索 = importlib.import_module("检索")
        if hasattr(检索, "加载向量"):
            检索.加载向量()
    except Exception as 错误:
        parser.error(f"无法读取项目的检索或向量：{type(错误).__name__}: {错误}")

    模型 = None
    if args.reranker:
        try:
            from sentence_transformers import CrossEncoder
            模型 = CrossEncoder(args.reranker, device="cpu")
        except Exception as 错误:
            parser.error(f"无法加载精排模型：{type(错误).__name__}: {错误}")

    print(f"候选深度 {深度} | 命中门槛前 3 | 精排 {args.reranker or '关闭'}")
    return 运行对照(检索, 题目, 深度, 模型)


if __name__ == "__main__":
    raise SystemExit(main())
