import argparse
import datetime
import json
from pathlib import Path
import sys

题库表 = {"v0.1": "评测题.json", "v0.2": "评测题_v02.json"}
parser = argparse.ArgumentParser(description="默认按网页 RRF 入口评测。提供字面权重时运行归一混合对照。")
parser.add_argument("版本", nargs="?", default="v0.1", choices=题库表)
parser.add_argument("字面权重", nargs="?", type=float)
参数 = parser.parse_args()
版本 = 参数.版本
字面权重 = 参数.字面权重
if 字面权重 is not None and not 0 <= 字面权重 <= 1:
    parser.error("字面权重必须在 0 和 1 之间。")
模式 = "RRF" if 字面权重 is None else f"归一混合（字面权重={字面权重}）"
文件模式 = "rrf" if 字面权重 is None else f"权{字面权重}"
报告目录 = Path(__file__).resolve().parent
sys.path.insert(0, str(报告目录.parent))

from apidemo import AskRequest, ask
from 问答 import 检索模块, 问模型

题库 = 题库表[版本]
with (报告目录 / 题库).open(encoding="utf-8") as f:
    包 = json.load(f)
题目 = 包["题目"]
时间 = datetime.datetime.now().strftime("%Y%m%d_%H%M")
行s = []
成功数 = 0
出错数 = 0
for 题 in 题目:
    问题 = 题["问题"]
    print(f"[{版本}] 第 {题['题号']} 题…", flush=True)
    try:
        if 字面权重 is None:
            答案 = ask(AskRequest(question=问题))["answer"]
        else:
            答案 = 问模型(问题, 检索模块.检索混合(问题, 字面权重=字面权重))
        状态 = "正常"
        成功数 += 1
    except Exception as e:
        状态 = "运行出错"
        错误信息 = f"{type(e).__name__}: {e}"
        出错数 += 1
    if 状态 == "正常":
        中段 = f"- 【状态】：正常\n- 【系统答案】：{答案}"
    else:
        中段 = f"- 【状态】：运行出错（不计分母）\n- 【错误】：{错误信息}"
    行s.append(f"""
## 第 {题['题号']} 题（{题['类型']}）
- 问题：{问题}
{中段}
- 【标准要点】：{'；'.join(题['要点'])}
- 【标准出处】：{题['出处']}
""")

头 = f"""# 跑批原始输出 · 题库 {版本}
- 检索模式：{模式}
- 索引：{len(检索模块.全部块)} 块，指纹 {检索模块.索引指纹(检索模块.全部块)}
- 题库版本：{版本}（{包['题数']} 题：{题库}）
- 跑批时间：{时间}
- 脚本：评测.py ｜ temperature=0 ｜ top-k=3
- 统计：成功 {成功数} / 出错 {出错数}（分母＝成功数）
- 说明：本文件只记原始答案，判定与依据见 `成绩单_{版本}_{时间}.md`
"""
报告 = 报告目录 / f"跑批原始_{版本}_{文件模式}_{时间}.md"
报告.write_text(头 + "\n".join(行s), encoding="utf-8")
print(f"完成 → {报告.name}（成功 {成功数} / 出错 {出错数}）")
raise SystemExit(int(出错数 > 0))
