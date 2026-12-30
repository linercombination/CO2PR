# -*- coding: utf-8 -*-
"""Generate the final-architecture diagrams for CO2PR Notebook (Pillow).

Run from the repository root:
    python scripts/draw_architectures.py            # all 10 diagrams
    python scripts/draw_architectures.py overall    # one diagram
"""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import math
import re
import sys

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"
OUT = Path(__file__).resolve().parent.parent / "docs" / "architecture" / "diagrams"
OUT.mkdir(parents=True, exist_ok=True)

BG = "#FBFCFD"

# done = 当前 v0.1 已实现；part = 部分/仅文献路径；plan = 最终目标未实现；
# ext = 复用/二开组件；pink = 隔离域；white = 中性说明。
STYLES = {
    "done":  dict(fill="#E7F5EC", line="#2E8B57", title="#14532D", text="#1F3D2B"),
    "part":  dict(fill="#FFF6E5", line="#C98A1B", title="#7A4B00", text="#6B4A12"),
    "plan":  dict(fill="#EAF2FD", line="#3B73C4", title="#1E3A8A", text="#1F3A5F"),
    "ext":   dict(fill="#F1EDFB", line="#7C5CC4", title="#4C1D95", text="#3F2A6B"),
    "pink":  dict(fill="#FDF2F8", line="#BE185D", title="#831843", text="#7A1F4B"),
    "white": dict(fill="#FFFFFF", line="#9AA3AE", title="#111827", text="#374151"),
    "band":  dict(fill="#FBFCFD", line="#D9E1E8", title="#374151", text="#374151"),
}

LEGEND = [
    ("已实现", "done"),
    ("部分", "part"),
    ("目标", "plan"),
    ("复用/二开", "ext"),
    ("隔离", "pink"),
]


def font(sz, b=False):
    return ImageFont.truetype(FB if b else FR, sz)


def wrap(d, text, fnt, maxw):
    """Word-aware wrap: keep ASCII words/paths together where possible, break CJK per char."""
    lines = []
    for para in text.split("\n"):
        cur = ""
        tokens = re.findall(r"[A-Za-z0-9_.<>+=*%:;,#@()\[\]{}-]+|[ \t]+|/|.", para)
        for tok in tokens:
            if tok.isspace():
                if cur and not cur.endswith(" "):
                    cur += " "
                continue
            if d.textlength(cur + tok, font=fnt) <= maxw:
                cur += tok
                continue
            if cur.strip():
                lines.append(cur.rstrip())
                cur = ""
            # token might still be too long on a fresh line
            while d.textlength(tok, font=fnt) > maxw and len(tok) > 1:
                part = ""
                for ch in tok:
                    if part and d.textlength(part + ch, font=fnt) > maxw:
                        break
                    part += ch
                lines.append(part)
                tok = tok[len(part):]
            cur = tok
        if cur.strip():
            lines.append(cur.rstrip())
    return lines


def box(d, x, y, w, h, title, body="", style="plan", title_size=19, body_size=13, tag="", body_gap=7):
    s = STYLES[style]
    d.rounded_rectangle((x, y, x + w, y + h), radius=13, fill=s["fill"], outline=s["line"], width=3)
    pad = 15
    tf = font(title_size, True)
    maxw = w - 2 * pad
    if tag:
        tgf = font(12, True)
        tgw = d.textlength(tag, font=tgf) + 14
        d.rounded_rectangle((x + w - pad - tgw, y + 9, x + w - pad, y + 29), radius=7, fill=s["line"])
        d.text((x + w - pad - tgw + 7, y + 11), tag, font=tgf, fill="white")
        maxw = w - 2 * pad - tgw - 8
    ty = y + 9
    for ln in wrap(d, title, tf, maxw)[:2]:
        d.text((x + pad, ty), ln, font=tf, fill=s["title"])
        ty += title_size + 5
    by = ty + 3
    bf = font(body_size)
    for ln in wrap(d, body, bf, w - 2 * pad):
        if by + body_size > y + h - 4:
            break
        d.text((x + pad, by), ln, font=bf, fill=s["text"])
        by += body_size + body_gap


def arrow(d, pts, color="#4B5563", width=4, head=11, dashed=False, label=None, lpos=None, lsize=12):
    for a, b in zip(pts[:-1], pts[1:]):
        if dashed:
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            n = max(1, int(seg // 12))
            for i in range(0, n, 2):
                t0 = i / n
                t1 = min(1, (i + 1) / n)
                d.line([(a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0),
                        (a[0] + (b[0] - a[0]) * t1, a[1] + (b[1] - a[1]) * t1)], fill=color, width=width)
        else:
            d.line([a, b], fill=color, width=width)
    (x1, y1), (x2, y2) = pts[-2], pts[-1]
    ang = math.atan2(y2 - y1, x2 - x1)
    d.polygon([(x2, y2),
               (x2 - head * math.cos(ang - 0.42), y2 - head * math.sin(ang - 0.42)),
               (x2 - head * math.cos(ang + 0.42), y2 - head * math.sin(ang + 0.42))], fill=color)
    if label:
        lf = font(lsize)
        lx, ly = lpos or ((x1 + x2) / 2, (y1 + y2) / 2 - 20)
        tw = d.textlength(label, font=lf)
        d.rectangle((lx - 3, ly - 1, lx + tw + 3, ly + lsize + 3), fill=BG)
        d.text((lx, ly), label, font=lf, fill="#374151")


def legend(d, x, y):
    """Draw the status legend at the top-right of the header."""
    cx = x
    for label, style in LEGEND:
        s = STYLES[style]
        d.rounded_rectangle((cx, y + 2, cx + 18, y + 18), radius=4, fill=s["fill"], outline=s["line"], width=2)
        d.text((cx + 24, y), label, font=font(12), fill="#4B5563")
        cx += 24 + d.textlength(label, font=font(12)) + 18


def header(d, w, title, subtitle, show_legend=True):
    d.text((44, 22), title, font=font(34, True), fill="#111827")
    d.text((44, 74), subtitle, font=font(15), fill="#6B7280")
    if show_legend:
        legend(d, w - 540, 52)
    d.line([(44, 108), (w - 44, 108)], fill="#E2E8E3", width=2)


def band(d, x, y, w, h, label):
    d.rounded_rectangle((x, y, x + w, y + h), radius=14, fill="#FBFCFD", outline="#D9E1E8", width=2)
    d.text((x + 14, y + 7), label, font=font(16, True), fill="#5B6573")


def notes(d, x, y, items, size=14, gap=27, maxw=1820):
    """Each item is (text, color). Long text is wrapped."""
    cy = y
    for text, color in items:
        for ln in wrap(d, text, font(size), maxw):
            d.text((x, cy), ln, font=font(size), fill=color)
            cy += size + 7
        cy += gap - (size + 7) if gap else 0
    return cy


def save(img, name):
    img.save(OUT / f"{name}.png")


# =====================================================================
# 1. overall
# =====================================================================
def draw_overall():
    W, H = 1960, 1270
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "CO2PR Agent 最终整体架构",
           "Open Notebook UI → FastAPI → LangGraph Runtime → 功能服务/确定性工具 → SQLite + FTS5 + FAISS + 原件；LangSmith 观测，本地 sealed 隔离 · 状态见 docs/status.md")

    band(d, 30, 124, 1900, 104, "L1 交互与入口（D）")
    box(d, 56, 150, 380, 66, "Open Notebook 二开 UI", "Next.js/React 工作台 + ArtifactRenderer", "ext", title_size=17, body_size=12, tag="二开")
    box(d, 456, 150, 290, 66, "CLI（保留）", "既有命令 + 调用 FastAPI", "done", title_size=17, body_size=12, tag="已实现")
    box(d, 766, 150, 330, 66, "HTTP 客户端", "脚本 / 自动化 / 多端；只做客户端", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1116, 150, 360, 66, "保留的交互能力", "citation 卡片 · 页码 · PDF 跳页 · trace/verify · 复核", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1496, 150, 390, 66, "入口约束", "不直连 SQLite/原件；不绕过 trace；不把整篇 PDF 外发", "white", title_size=17, body_size=12)

    band(d, 30, 240, 1900, 100, "L2 后端 API（D → E）")
    box(d, 56, 266, 560, 60, "FastAPI + Uvicorn + Pydantic + OpenAPI", "/api/ask · session · trace · verify · sources · artifacts · review · upload · /pdf/<sha>", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 636, 266, 380, 60, "统一契约", "请求/响应模型 · 错误语义 · 流式/SSE · 兼容旧 CLI/HTTP", "plan", title_size=17, body_size=12)
    box(d, 1036, 266, 400, 60, "只读原件服务", "/pdf/<sha> Range 读取 · SHA 复核 · Zotero 路径只读 / 上传副本", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1456, 266, 430, 60, "配置与审计", "本地优先 · secrets 仅环境变量 · 不暴露 sealed", "white", title_size=17, body_size=12)

    band(d, 30, 360, 1900, 280, "L3 LangGraph Runtime（E）")
    box(d, 56, 388, 150, 100, "load_session", "thread_id=session_id；恢复/创建", "plan", title_size=16, body_size=11)
    box(d, 226, 388, 250, 100, "plan_query", "规则+LLM：语言/意图/数值时长约束/中英改写/子查询；LLM 失败回退别名表", "plan", title_size=17, body_size=12)
    box(d, 496, 388, 140, 100, "route", "mode 优先；三路子图", "plan", title_size=16, body_size=11)
    box(d, 656, 388, 560, 100, "功能子图：literature / numeric / metadata", "literature：混合检索 → evidence_span → claims；numeric：run.query(as-of,delay) → forecast/compare → artifact；metadata：sources 查询", "plan", title_size=17, body_size=12)
    box(d, 1236, 388, 400, 100, "validate_citations → persist → finalize", "只接受给定 evidence_id；回执写 langsmith_run_id；输出答案+引用+Artifact", "plan", title_size=17, body_size=12)

    box(d, 56, 520, 560, 100, "当前 v0.1（已实现）", "qa.ask 薄运行时：FTS5 → 证据摘录/可选 DeepSeek → claims 校验 → 持久化；trace/verify 独立；无 LangGraph/工具 allowlist/LangSmith", "part", title_size=17, body_size=12, tag="部分")
    arrow(d, [(206, 438), (226, 438)], color="#3B73C4")
    arrow(d, [(476, 438), (496, 438)], color="#3B73C4")
    arrow(d, [(636, 438), (656, 438)], color="#3B73C4")
    arrow(d, [(1216, 438), (1236, 438)], color="#3B73C4")
    box(d, 636, 520, 380, 100, "langgraph-checkpoint-sqlite", "data/langgraph-checkpoints.sqlite；恢复/人工中断；非业务事实源", "plan", title_size=17, body_size=12)
    box(d, 1036, 520, 430, 100, "LangSmith（观测/开发集）", "节点/工具/检索/模型 I/O · dev experiments；非事实源；只发必要片段", "ext", title_size=17, body_size=12, tag="复用")
    box(d, 1486, 520, 400, 100, "sealed truth / 人工标注", "evals/sealed；运行时/检索/模型/LangSmith 不可读；只评不调参", "pink", title_size=17, body_size=12, tag="隔离")
    arrow(d, [(1436, 488), (1436, 505), (1251, 505), (1251, 520)], color="#9CA3AF", dashed=True)
    arrow(d, [(246, 216), (246, 266)], color="#3B73C4")
    arrow(d, [(601, 216), (601, 266)], color="#3B73C4")
    arrow(d, [(700, 326), (700, 360)], color="#3B73C4")
    arrow(d, [(876, 640), (876, 656)], color="#3B73C4")

    band(d, 30, 656, 1900, 160, "L4 功能服务")
    box(d, 56, 684, 360, 118, "文献 / RAG（02、10）", "MinerU parse_units · 混合检索 · evidence_span · 6–8 条证据 · claims/citations", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 436, 684, 330, 118, "数值 / 时序（05）", "science_* · 基线 + TSFM · as-of/delay · compare · 显式评分", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 786, 684, 320, 118, "View Artifact（09）", "output_artifacts · Flint chart · table/form/timeline/evidence · digitized_*", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1126, 684, 320, 118, "寻踪与回执（06）", "trace/verify · receipts · tool_calls · human_reviews · LangSmith run_id", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1466, 684, 420, 118, "独立评测（07）", "LangSmith dev experiments · Ragas · 自定义 evaluator · 本地 sealed runner", "plan", title_size=17, body_size=12, tag="目标")

    band(d, 30, 836, 1900, 130, "L5 共用确定性工具（I，04）")
    box(d, 56, 864, 600, 86, "source.* · parse.* · evidence.* · provenance.*", "读取/检索/摘录/span · trace/verify/receipt；确定性 · 不调用 LLM", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 676, 864, 560, 86, "run.* · forecast.* · compare.* · artifact.*", "as-of/delay 查询 · 基线/预测/比较/评分 · 工件创建/校验/导出", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1256, 864, 630, 86, "review.* · tool_calls · allowlist/预算/超时", "schema 校验 · 每次调用写回执；eval/sealed 无工具可达", "plan", title_size=17, body_size=12, tag="目标")

    band(d, 30, 996, 1900, 180, "L6 数据与存储（C）")
    box(d, 56, 1024, 420, 120, "SQLite 项目库 data/notebook.sqlite", "sources/artifacts/parse_units/chunks/evidence_span/sessions/claims/citations/receipts/science_*/output_artifacts", "part", title_size=17, body_size=12, tag="部分")
    box(d, 496, 1024, 300, 120, "FTS5 + FAISS", "BM25 sparse · bge-m3 1024d dense；派生可重建", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 816, 1024, 330, 120, "原件文件系统", "Zotero 路径只读 · data/sources/<sha>.pdf；SHA-256 复核；不存 BLOB", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1166, 1024, 300, 120, "LangGraph checkpoint", "data/langgraph-checkpoints.sqlite；非业务事实源", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1486, 1024, 400, 120, "sealed truth / 人工标注", "evals/sealed；运行时/检索/模型/LangSmith 不可读", "pink", title_size=17, body_size=12, tag="隔离")

    arrow(d, [(876, 816), (876, 836)], color="#3B73C4")
    arrow(d, [(876, 966), (876, 996)], color="#3B73C4")

    notes(d, 44, 1196, [
        ("事实源：原件（SHA-256）+ 项目 SQLite 的 sources / artifacts / parse_units / evidence_span / sessions / claims / citations / receipts / science_* / output_artifacts。派生可重建：FTS5、FAISS、pages、chunks。", "#4B5563"),
        ("非事实源：LangSmith（观测/开发集）、LangGraph checkpoint（执行状态）、Open Notebook 前端、Flint 渲染。LLM 只做 query planning 与 evidence-grounded synthesis；不选证据、不算数值、不读真值。", "#6B7280"),
        ("蓝色=最终目标（尚未实现），绿色=当前 v0.1 已实现，琥珀=部分；逐项差距与验收见 docs/status.md，组件实现见 docs/implementation/final-module-implementation.md。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "overall")


# =====================================================================
# 2. functions
# =====================================================================
def draw_functions():
    W, H = 1960, 1010
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "功能架构总览：A–L 流程与最终组件",
           "上：A–L 用户流程（最终） · 下：支撑流程的最终组件（复用/二开 + 自研核心）；编号对应 docs/architecture/functional/01–10")

    band(d, 30, 124, 1900, 350, "1. 用户流程 A–L（最终）")
    box(d, 56, 160, 286, 110, "A 输入", "Zotero 只读 · SI/源表 · 上传副本（01、02）", "part", title_size=18, body_size=12, tag="部分")
    box(d, 362, 160, 286, 110, "B 原件与解析", "SHA-256 · artifacts/role · MinerU parse_units（Poppler 回退）", "part", title_size=18, body_size=12, tag="部分")
    box(d, 668, 160, 286, 110, "C 数据", "SQLite v2 · FTS5 · FAISS · 原件文件系统 · checkpoint/sealed 独立", "plan", title_size=18, body_size=12, tag="目标")
    box(d, 974, 160, 286, 110, "D 入口与工作台", "Open Notebook 二开 UI（保留 citation/trace/PDF）→ FastAPI", "plan", title_size=18, body_size=12, tag="目标")
    box(d, 1280, 160, 286, 110, "E Runtime", "LangGraph 节点/状态/预算/检查点/人工中断；LangSmith trace", "plan", title_size=18, body_size=12, tag="目标")
    box(d, 1586, 160, 290, 110, "F 趋势预测", "run.query(as-of,delay) → 基线/TSFM → View Artifact → 显式评分", "plan", title_size=18, body_size=12, tag="目标")
    box(d, 1586, 320, 290, 110, "G 条件比较", "同窗逐运行汇总 · 覆盖/网格 · 不排名/不因果", "plan", title_size=18, body_size=12, tag="目标")
    box(d, 1280, 320, 286, 110, "H 文献问答", "混合 RAG · evidence_span · claims/citations · abstain", "part", title_size=18, body_size=12, tag="部分")
    box(d, 974, 320, 286, 110, "I 共用工具", "source/parse/evidence/provenance/run/forecast/compare/artifact/review", "plan", title_size=18, body_size=12, tag="目标")
    box(d, 668, 320, 286, 110, "J 结果/工件/回执", "答案/引用 · View Artifact（Flint）· receipts · trace/verify", "part", title_size=18, body_size=12, tag="部分")
    box(d, 362, 320, 286, 110, "K 独立评测", "LangSmith dev + Ragas + 自定义 evaluator · 本地 sealed runner", "plan", title_size=18, body_size=12, tag="目标")
    box(d, 56, 320, 286, 110, "L 封存真值/标注", "evals/sealed · 运行时/检索/模型/LangSmith 不可读", "pink", title_size=18, body_size=12, tag="隔离")
    for x in (342, 648, 954, 1260, 1566):
        arrow(d, [(x, 215), (x + 20, 215)], color="#3B73C4")
    arrow(d, [(1731, 270), (1731, 320)], color="#3B73C4")
    arrow(d, [(1586, 375), (1566, 375)], color="#3B73C4")
    arrow(d, [(1280, 375), (1260, 375)], color="#3B73C4")
    arrow(d, [(974, 375), (954, 375)], color="#3B73C4")
    arrow(d, [(668, 375), (648, 375)], color="#3B73C4")
    arrow(d, [(362, 375), (342, 375)], color="#3B73C4")
    arrow(d, [(342, 375), (362, 375)], color="#BE185D", dashed=True)

    band(d, 30, 486, 1900, 350, "2. 最终组件（复用/二开 + 自研核心）")
    comps = [
        ("Open Notebook（UI）", "二开", "ext", "Next.js/React 工作台；只做 UI；ArtifactRenderer；不接管 RAG/事实源"),
        ("FastAPI 后端", "自研", "plan", "Uvicorn/Pydantic/OpenAPI；收口 CLI/HTTP 与 Open Notebook 接口；/api/artifacts、/api/review"),
        ("LangGraph Runtime", "复用+自研", "plan", "节点/状态/预算/allowlist/检查点/人工中断；langgraph-checkpoint-sqlite；DeepSeek 仅 plan/synthesize"),
        ("MinerU 解析", "复用", "ext", "parse_units/bbox/表格/图注/公式/OCR；独立 Python 3.12 子进程；Poppler 回退；版本化"),
        ("混合 RAG", "自研+复用", "plan", "FTS5 BM25 + bge-m3/FAISS → RRF → bge-reranker-v2-m3 → MMR/覆盖 → evidence_span → claims"),
        ("run store / 数值时序", "自研", "plan", "science_*；基线 persistence/early mean/trend；Chronos 或 TimesFM/Moirai；as-of/delay；compare/score"),
        ("View Artifact + Flint", "自研+复用", "ext", "output_artifacts 契约；Flint chart；table/form/timeline/evidence；交互回调后端；导出+provenance"),
        ("LangSmith", "复用", "ext", "LangGraph trace + dev experiments/看板；只放 dev；非事实源；只发必要片段"),
        ("Ragas + 自定义 evaluator", "复用+自研", "plan", "faithfulness/context；citation support/abstain/scope/trace/verify；LLM-as-judge 仅辅助"),
        ("sealed truth + 本地 runner", "自研/隔离", "pink", "evals/sealed；30–50 冻结问题；最终只评一次；运行时/检索/模型不可读"),
    ]
    xs = [56, 426, 796, 1166, 1536]
    for i, (title, tag, style, body) in enumerate(comps):
        col, row = i % 5, i // 5
        box(d, xs[col], 524 + row * 146, 350, 128, title, body, style, title_size=17, body_size=12, tag=tag)

    notes(d, 44, 860, [
        ("当前 v0.1：A/B/C 的文献部分 → H（FTS5 检索 + 证据摘录/可选 DeepSeek）→ J 的文献链，入口为 CLI 与临时单页 Web；MinerU/混合 RAG/View Artifact/LangGraph/LangSmith/sealed 尚未实现。", "#4B5563"),
        ("边界：原始文献只读；Zotero 不写；不把整篇 PDF 交给模型或 LangSmith；评测真值运行时不可读；数值/图表只由确定性工具产出；L 封存真值只进 K 的本地 runner。", "#6B7280"),
        ("复用/二开分工与语料内候选见 docs/implementation/module-reuse-matrix.md；S01–S13 / R01–R16 最终实现见 docs/implementation/final-module-implementation.md；差距见 docs/status.md。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "functions")

# =====================================================================
# 3. interaction
# =====================================================================
def draw_interaction():
    W, H = 1960, 1010
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "交互与工作台：Open Notebook 二开 UI → FastAPI → LangGraph",
           "UI 只做展示与交互；事实/检索/证据/回执由我们的 FastAPI + LangGraph + SQLite 提供；保留 citation/trace/PDF 服务与 ArtifactRenderer")

    band(d, 40, 124, 600, 590, "A 前端：Open Notebook fork（Next.js/React，只做 UI）")
    box(d, 60, 160, 270, 160, "笔记本 / 来源浏览", "notebook · source 视图；范围/集合选择；文献库列表", "ext", title_size=17, body_size=12, tag="二开")
    box(d, 350, 160, 270, 160, "提问与模式", "question · scope · mode=evidence/llm/auto；numeric 入口（趋势/比较）", "ext", title_size=17, body_size=12)
    box(d, 60, 340, 270, 160, "答案与引用卡片", "claims/citations · 页码 · 证据摘录 · 警告（低文本/OCR）· abstain 说明", "ext", title_size=17, body_size=12)
    box(d, 350, 340, 270, 160, "原文、trace 与 verify", "PDF 跳页 /pdf/<sha> · claim→citation→evidence_span · 核验报告 · 人工复核", "ext", title_size=17, body_size=12)
    box(d, 60, 520, 270, 160, "ArtifactRenderer", "Flint chart · table · JSON Schema form · timeline · evidence · digitized_*", "ext", title_size=17, body_size=12)
    box(d, 350, 520, 270, 160, "导入与上传", "上传 PDF → data/sources/<sha>.pdf；Zotero/SI 导入入口；只读原件", "ext", title_size=17, body_size=12)

    band(d, 660, 124, 490, 590, "B FastAPI 后端（我们的服务）")
    eps = [
        ("POST /api/ask", "question/scope/mode", "plan", ""),
        ("GET /api/session/{id}", "回放答案/引用", "plan", ""),
        ("GET /api/trace/{id}", "出处链", "plan", ""),
        ("POST /api/verify", "重算/重读/重抽", "part", "部分"),
        ("GET /api/sources", "来源/解析/覆盖", "part", ""),
        ("POST /api/upload", "上传副本·SHA", "part", ""),
        ("GET /api/artifacts/{id}", "View Artifact", "plan", ""),
        ("POST /api/review", "人工复核", "plan", ""),
        ("GET /pdf/{sha}", "Range 只读原件", "part", ""),
        ("OpenAPI / docs", "Pydantic 契约", "plan", ""),
    ]
    for i, (title, body, style, tag) in enumerate(eps):
        col, row = i % 2, i // 2
        box(d, 680 + col * 230, 160 + row * 96, 210, 78, title, body, style, title_size=14, body_size=11, tag=tag, body_gap=4)

    band(d, 1170, 124, 750, 590, "C LangGraph Runtime 与保留服务")
    box(d, 1190, 160, 710, 90, "LangGraph Runtime（03）", "load_session → plan_query → route → literature/numeric/metadata → tool nodes → synthesize/evidence → validate_citations → persist → finalize", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1190, 268, 340, 120, "证据/检索服务（02、10）", "MinerU parse_units · FTS5 BM25 + bge-m3/FAISS → RRF → rerank → evidence_span → 6–8 条证据", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1550, 268, 350, 120, "数值 / Artifact（05、09）", "run.query(as-of,delay) → forecast/compare → output_artifacts · Flint chart_spec", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1190, 406, 340, 120, "寻踪/核验（06）", "trace · verify · receipts · human_reviews · langsmith_run_id；本地权威", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1550, 406, 350, 120, "LangSmith（观测/开发集）", "节点/工具/检索/模型 I/O · dev experiments；非事实源；只发必要片段", "ext", title_size=17, body_size=12, tag="复用")
    box(d, 1190, 544, 710, 110, "保留的 citation / trace / PDF 服务", "citation 卡片数据 · trace/verify 报告 · /pdf/<sha> Range 读取 · Artifact 元数据；由 FastAPI 暴露，UI 只渲染", "part", title_size=17, body_size=12, tag="部分")

    band(d, 40, 734, 1880, 140, "D 数据与隔离")
    box(d, 60, 770, 460, 88, "SQLite 项目库 data/notebook.sqlite", "sources/artifacts/parse_units/evidence_span/sessions/claims/citations/receipts/output_artifacts", "part", title_size=16, body_size=12, tag="部分")
    box(d, 540, 770, 420, 88, "原件（只读）", "Zotero 路径 · data/sources/<sha>.pdf；SHA 复核；不存 BLOB", "part", title_size=16, body_size=12)
    box(d, 980, 770, 330, 88, "LangGraph checkpoint", "data/langgraph-checkpoints.sqlite；非事实源", "plan", title_size=16, body_size=12, tag="目标")
    box(d, 1330, 770, 280, 88, "sealed truth", "运行时/检索/模型不可读", "pink", title_size=16, body_size=12, tag="隔离")
    box(d, 1630, 770, 270, 88, "LangSmith", "仅必要片段；非事实源", "ext", title_size=16, body_size=12)

    arrow(d, [(620, 405), (680, 405)], color="#4B5563")
    arrow(d, [(1150, 205), (1190, 205)], color="#3B73C4")
    arrow(d, [(1360, 250), (1360, 268)], color="#3B73C4")
    arrow(d, [(1725, 250), (1725, 268)], color="#3B73C4")
    arrow(d, [(900, 714), (900, 770)], color="#4B5563", dashed=True)

    notes(d, 44, 900, [
        ("当前 v0.1：临时自研单页 Web → 标准库 HTTP → qa.ask（FTS5 + 证据摘录/可选 DeepSeek）→ SQLite；已有引用卡片、PDF 跳页、trace/verify、上传；无 FastAPI、Open Notebook、LangGraph、ArtifactRenderer。", "#4B5563"),
        ("目标：Open Notebook 只做 UI，API client 指向我们的 FastAPI；citation/trace/PDF/Artifact 服务保留；前端不持有事实源、不自行计算权威数值；as-of/筛选交互回调后端工具重算。", "#6B7280"),
        ("边界：不把 Open Notebook 自带 RAG/向量库/数据库当事实源；不把整篇 PDF 发给模型/LangSmith；sealed truth 不暴露给 API/UI；详见 01-interaction-workspace.md 与 09-view-artifacts.md。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "interaction")


# =====================================================================
# 4. literature-evidence
# =====================================================================
def draw_literature_evidence():
    W, H = 1960, 990
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "文献解析、索引、证据与寻踪（最终）",
           "Zotero/SI/源表 → 原件/SHA → MinerU/Poppler 版本化解析 → parse_units → chunks → 混合检索 → evidence_span → claims/citations → trace/verify/回执")

    band(d, 30, 124, 1900, 150, "1 来源与原件（A）")
    box(d, 56, 156, 300, 100, "Zotero 已核验 146 篇", "metadata · 正文 PDF 路径 · 只读；不写 Zotero", "part", title_size=17, body_size=12, tag="部分")
    box(d, 376, 156, 330, 100, "SI / 源表 / 作者数据", "role=si/source_data/figure；本机 Weseler/PiperION TXT（只读，未入库）", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 726, 156, 280, 100, "上传副本", "data/sources/<sha>.pdf；上传才复制", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1026, 156, 400, 100, "artifacts + artifact_source", "sha256 · role · kind/media_type · version · license · source_ref · 来源回执", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1446, 156, 440, 100, "SHA-256 复核", "146/146 与 results.jsonl 一致 · 594.6 MB · 只引用不复制", "done", title_size=17, body_size=12, tag="已实现")
    arrow(d, [(356, 206), (376, 206)], color="#4B5563")
    arrow(d, [(706, 206), (726, 206)], color="#4B5563")
    arrow(d, [(1006, 206), (1026, 206)], color="#4B5563")
    arrow(d, [(1426, 206), (1446, 206)], color="#4B5563")
    arrow(d, [(1600, 256), (1600, 286)], color="#3B73C4")

    band(d, 30, 286, 1900, 170, "2 解析与版本（B）")
    box(d, 56, 320, 350, 120, "MinerU 主解析", "独立 Python 3.12 环境/子进程；版面/表格/公式/图注/OCR；CPU；版本/配置入库", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 426, 320, 300, 120, "Poppler 回退/基线", "页文本 · 低文本页标记；当前 3,035 页/13,398 chunks；135 ok + 11 partial", "part", title_size=17, body_size=12, tag="部分")
    box(d, 746, 320, 360, 120, "parse_versions", "parser · model/version · config · 页覆盖率 · OCR/低文本 · status；重解析新增版本", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1126, 320, 420, 120, "parse_units", "section/paragraph/table/table_cell/figure_caption/equation · bbox · page · section_path · order · parent", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1566, 320, 320, 120, "pages / 原件", "页码 · 印刷页 · 图内数值不靠 OCR 猜；可回查 SHA", "white", title_size=17, body_size=12)
    arrow(d, [(726, 380), (746, 380)], color="#4B5563")
    arrow(d, [(230, 440), (230, 460), (900, 460), (900, 440)], color="#3B73C4")
    arrow(d, [(1106, 380), (1126, 380)], color="#3B73C4")
    arrow(d, [(1546, 380), (1566, 380)], color="#3B73C4")
    arrow(d, [(800, 456), (800, 476)], color="#3B73C4")

    band(d, 30, 476, 1900, 350, "3 检索、证据与引用（C、H、J）")
    box(d, 56, 510, 300, 100, "chunks", "250–450 词 · 表格/图注独立 · section_path/bbox · 重叠约 40 词", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 376, 510, 300, 100, "chunks_fts + FAISS", "BM25 top100 · bge-m3/FAISS top100 · 派生可重建", "part", title_size=17, body_size=12, tag="部分")
    box(d, 696, 510, 340, 100, "RRF → rerank → MMR", "k=60 → bge-reranker-v2-m3 top40 → 每篇≤3 / MMR λ=0.7 → 6–8 条", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1056, 510, 360, 100, "evidence_span", "quote · page · char_start/end · bbox · quote_hash · parse_id", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1436, 510, 450, 100, "claims → citations", "evidence 摘录 或 DeepSeek claims[{text,evidence_ids}]；仅接受给定 evidence_id；无效丢弃/abstain", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 56, 640, 380, 120, "trace", "claim → citation → evidence_span → chunk → parse_unit → parse_version → artifact SHA → source", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 456, 640, 380, 120, "verify", "重算 SHA · 重读/重抽页 · 核对 quote/char/bbox；等级：完整性/源匹配/定位/解释/人工复核", "part", title_size=17, body_size=12, tag="部分")
    box(d, 856, 640, 380, 120, "receipts + LangSmith run_id", "本地为权威 · LangSmith 旁路 trace · 参数/版本/哈希/状态/warnings", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1256, 640, 300, 120, "预算与覆盖", "top100+100 → 40 → 6–8 · 子查询≤3 · 无命中 insufficient_evidence · 低文本 warning", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1576, 640, 310, 120, "human_reviews", "复核表单 · verdict/dispute · reviewer/time；未复核 = interpretation_verified=false", "plan", title_size=17, body_size=12, tag="目标")
    for x in (356, 676, 1036, 1416):
        arrow(d, [(x, 560), (x + 20, 560)], color="#4B5563")
    arrow(d, [(1500, 610), (1500, 625), (246, 625), (246, 640)], color="#4B5563")
    arrow(d, [(436, 700), (456, 700)], color="#4B5563")
    arrow(d, [(836, 700), (856, 700)], color="#4B5563")

    notes(d, 44, 858, [
        ("当前 v0.1（已实现）：146 篇 · SHA 146/146 · 3,035 页 · 13,398 chunks · 135 ok + 11 partial；Poppler 页文本 + FTS5/BM25 + 证据摘录 + 可选 DeepSeek claims 校验 + trace/verify + 回执；7 个单测。", "#4B5563"),
        ("目标（未实现）：MinerU parse_units/表格/图注/bbox/OCR · evidence_span 独立表 · FAISS/bge-m3/RRF/reranker · SI/源表 · human_reviews · LangSmith run_id · 结构感知 chunk。", "#3B73C4"),
        ("边界：原件只读；图内数值不靠 OCR 猜，数字化结果为 digitized_* artifact + 人工确认；表格/图注可检索但不摊平成正文；不把整篇 PDF 发模型/LangSmith；详见 02、06、10。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "literature-evidence")


# =====================================================================
# 5. rag
# =====================================================================
def draw_rag():
    W, H = 1960, 1035
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "RAG 最终流水线（evidence-first，不分阶段）",
           "MinerU 结构 chunk + FTS5 BM25 + bge-m3/FAISS dense → RRF → bge-reranker-v2-m3 → MMR/多篇覆盖 → evidence_span → claims/citations；LangGraph 编排 · LangSmith 观测 · sealed 评测")

    band(d, 30, 124, 1900, 140, "1 查询规划与路由")
    box(d, 56, 148, 180, 110, "问题", "原问题保留；语言检测；scope 显式", "white", title_size=17, body_size=12)
    box(d, 256, 148, 460, 110, "plan_query（LangGraph）", "规则+LLM：语言/意图（单篇/机制/跨篇/数值/元数据/无据）· 数值/时长约束（over 100 h、200 mA cm-2）· 中英术语改写 · 1–3 英文查询 · 子查询≤3；LLM 失败回退别名表", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 736, 148, 420, 110, "范围/元数据过滤", "scope all/core/topic/method/background/source · role main/si/source_data · decision · year · venue · section_type · 低文本/OCR；默认排除 exclude/pending", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1176, 148, 330, 110, "route（mode 优先）", "literature · numeric · metadata · 显式评分", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1526, 148, 360, 110, "numeric 路由", "run.query(as-of,delay) → forecast/compare → View Artifact；不交给 LLM 计算", "plan", title_size=17, body_size=12, tag="目标")
    arrow(d, [(236, 203), (256, 203)], color="#3B73C4")
    arrow(d, [(716, 203), (736, 203)], color="#3B73C4")
    arrow(d, [(1156, 203), (1176, 203)], color="#3B73C4")
    arrow(d, [(1506, 203), (1526, 203)], color="#3B73C4")
    arrow(d, [(946, 258), (946, 278)], color="#3B73C4")
    arrow(d, [(946, 278), (336, 278), (336, 316)], color="#3B73C4")
    arrow(d, [(946, 278), (916, 278), (916, 316)], color="#3B73C4")

    band(d, 30, 290, 1900, 150, "2 召回与融合")
    box(d, 56, 316, 560, 100, "BM25（FTS5）top 100", "SQLite FTS5 porter unicode61 remove_diacritics 2；chunk 级；精确术语/缩写/数字强；作为 sparse 分支", "part", title_size=17, body_size=12, tag="部分")
    box(d, 636, 316, 560, 100, "Dense（bge-m3 + FAISS）top 100", "bge-m3（1024 维）离线 embedding · FAISS IndexFlatIP（可升级 HNSW）· 中英/跨语言/同义；模型版本/维度入库；可重建", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1216, 316, 320, 100, "过滤已生效", "role/decision/year/venue/section/OCR；默认排除 exclude/pending；SI 单独可控", "white", title_size=17, body_size=12)
    box(d, 1556, 316, 330, 100, "预算与超时", "单查询候选 ≤100+100；子查询 ≤3；总证据 ≤8；超时/预算终止入回执", "white", title_size=17, body_size=12)
    arrow(d, [(320, 416), (320, 476)], color="#3B73C4")
    arrow(d, [(916, 416), (916, 432), (336, 432), (336, 476)], color="#3B73C4")

    band(d, 30, 450, 1900, 155, "3 融合、重排与多样性")
    box(d, 56, 476, 300, 100, "RRF 融合 k=60", "初始 BM25/dense 0.5/0.5；融合参数入回执；候选/分数写 retrieval_log", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 376, 476, 380, 100, "bge-reranker-v2-m3 top 40", "cross-encoder；保留确定性增强：数值/时长 proximity、标题/章节/表格/图注、精确短语、主文优先", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 776, 476, 360, 100, "去重 · 每篇≤3 · MMR λ=0.7", "多篇题每篇≥1 · 重叠窗口合并 · 按篇子查询；避免 top-k 被一篇占满", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1156, 476, 350, 100, "候选与记录", "候选/分数/来源写 retrieval_log；rerank 模型版本与延迟入 trace；硬性数值约束优先", "plan", title_size=17, body_size=12)
    box(d, 1526, 476, 360, 100, "多跳 / 跨篇", "LangGraph 有界子图：decompose → per-paper/per-facet retrieve → merge → synthesize；最多 2–3 跳；每篇≥1", "plan", title_size=17, body_size=12, tag="目标")
    for x in (356, 756, 1136, 1506):
        arrow(d, [(x, 526), (x + 20, 526)], color="#3B73C4")
    arrow(d, [(956, 576), (956, 596), (300, 596), (300, 641)], color="#3B73C4")

    band(d, 30, 620, 1900, 140, "4 扩窗、上下文与生成")
    box(d, 56, 641, 400, 100, "扩窗：父块/章节/页邻块", "evidence_span：locator/char/bbox/page/parse_id；每条 500–900 字符；保留相反证据；不跨文件拼", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 476, 641, 380, 100, "上下文组装 6–8 条", "约 4–6k tokens · 按论文分组 · 不可信数据分隔符 · 标明来源类型（正文/表格/图注）", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 876, 641, 300, 100, "evidence 模式（默认）", "不调用 LLM；原文摘录 + 页码 + 引用", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1196, 641, 340, 100, "DeepSeek 归纳", "claims[{text,evidence_ids}] + unsupported[]；只用给定 evidence；不引用外部知识、不普适化", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1556, 641, 330, 100, "表格 / 图注 / SI", "表格独立 chunk（表头/单元格/坐标/caption）；图注独立；SI role=si；数值/时长 → numeric 路由", "plan", title_size=17, body_size=12, tag="目标")
    arrow(d, [(456, 691), (476, 691)], color="#3B73C4")
    arrow(d, [(856, 691), (876, 691)], color="#3B73C4")
    arrow(d, [(1026, 741), (1026, 758), (380, 758), (380, 801)], color="#3B73C4")
    arrow(d, [(1366, 741), (1366, 766), (400, 766), (400, 801)], color="#3B73C4")

    band(d, 30, 775, 1900, 140, "5 校验、持久化与输出")
    box(d, 56, 801, 360, 100, "validate_citations", "仅接受给定 evidence_id · 无效 claim 丢弃 · 无有效 claim → 回退/abstain", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 436, 801, 400, 100, "sessions/claims/citations/receipts", "检索候选 · 证据 ID · 模型/参数 · 回退 note · langsmith_run_id", "part", title_size=17, body_size=12, tag="部分")
    box(d, 856, 801, 330, 100, "trace / verify", "claim → citation → evidence_span → parse → SHA → source", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1206, 801, 320, 100, "答案 + 引用 + Artifact", "abstain 说明覆盖/低文本；数值/趋势 → View Artifact（Flint）", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1546, 801, 340, 100, "LangSmith dev + sealed", "trace/experiments 只放 dev；最终测试本地 sealed，只评不调参", "ext", title_size=17, body_size=12, tag="复用")
    for x in (416, 836, 1186, 1526):
        arrow(d, [(x, 851), (x + 20, 851)], color="#3B73C4")

    notes(d, 44, 940, [
        ("当前 v0.1 基础（已实现）：SQLite FTS5/BM25 · 中英别名/缩写 · 数值-时长 proximity · 证据摘录（默认离线）· 可选 DeepSeek claims 校验/回退 · trace/verify · 146 篇 / 13,398 chunks。", "#4B5563"),
        ("目标（未实现）：MinerU parse_units/结构 chunk · bge-m3/FAISS dense · RRF · bge-reranker-v2-m3 · MMR/多篇覆盖 · evidence_span 独立表 · LangGraph plan_query/多跳 · LangSmith/Ragas/sealed。", "#3B73C4"),
        ("不选：纯向量 RAG · 黑盒 RAG 框架作核心 · LLM 直接算数/生成图表数据 · 把整篇 PDF 给模型。详见 10-rag-pipeline.md 与 docs/status.md。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "rag")

# =====================================================================
# 6. runtime
# =====================================================================
def draw_runtime():
    W, H = 1960, 1072
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "LangGraph Runtime 与会话（最终）",
           "显式 State + 确定性节点 + 工具 allowlist/预算/检查点/人工中断；DeepSeek 只做 plan_query 与证据归纳；checkpoint 独立库，LangSmith 只做观测")

    band(d, 30, 124, 1900, 140, "1 入口与规划")
    box(d, 56, 150, 280, 90, "入口（D）", "Open Notebook UI / CLI；question · scope · mode", "part", title_size=17, body_size=12, tag="部分")
    box(d, 356, 150, 280, 90, "FastAPI", "Pydantic 契约 · 会话/回执接口", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 656, 150, 280, 90, "load_session", "thread_id=session_id；恢复/创建状态", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 956, 150, 400, 90, "plan_query", "规则+LLM：语言/意图/数值时长约束/中英改写/子查询；失败回退别名表；记录 prompt/model", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1376, 150, 510, 90, "route（mode 优先）", "literature · numeric · metadata · 显式评分；预算/停止条件；不自由 ReAct 循环", "plan", title_size=17, body_size=12, tag="目标")
    for x in (336, 636, 936, 1356):
        arrow(d, [(x, 195), (x + 20, 195)], color="#3B73C4")
    arrow(d, [(1620, 240), (1620, 278)], color="#3B73C4")
    arrow(d, [(1620, 278), (356, 278), (356, 310)], color="#3B73C4")
    arrow(d, [(1620, 278), (976, 278), (976, 310)], color="#3B73C4")
    arrow(d, [(1620, 278), (1590, 278), (1590, 310)], color="#3B73C4")

    band(d, 30, 290, 1900, 170, "2 路由子图（mode 优先）")
    box(d, 56, 310, 600, 130, "literature 子图（02、10）", "retrieve_bm25 + retrieve_dense → rrf → rerank → diversify → expand → synthesize/evidence → validate_citations；6–8 条证据", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 676, 310, 600, 130, "numeric 子图（05）", "run.query(as-of,delay) → baseline/forecast/compare → artifact.create → validate → persist；不读未来/真值", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1296, 310, 590, 130, "metadata 子图", "sources/parse_versions/parse_units 结构化查询；Pydantic 输出；不经检索/模型", "plan", title_size=17, body_size=12, tag="目标")
    arrow(d, [(356, 440), (356, 506)], color="#3B73C4")
    arrow(d, [(750, 440), (750, 506)], color="#3B73C4")
    arrow(d, [(1590, 440), (1590, 506)], color="#9CA3AF", dashed=True)

    band(d, 30, 476, 1900, 150, "3 工具节点、检查点与人工节点")
    box(d, 56, 506, 700, 100, "tool nodes（04）", "evidence.search/read/excerpt · run.ingest/read/query · forecast.trend/score · compare.conditions · artifact.* · provenance.trace/verify · review.*；allowlist/预算/超时", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 776, 506, 330, 100, "langgraph-checkpoint-sqlite", "data/langgraph-checkpoints.sqlite；thread_id=session_id；恢复/人工中断；非业务事实源", "plan", title_size=16, body_size=12, tag="目标")
    box(d, 1126, 506, 330, 100, "interrupt / resume", "View Artifact 表单 · 引用复核；提交写 human_reviews；不自动通过", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1476, 506, 410, 100, "LangSmith", "节点/工具/检索候选/模型 I/O/延迟；非事实源；只发必要片段", "ext", title_size=17, body_size=12, tag="复用")
    arrow(d, [(400, 606), (400, 672)], color="#3B73C4")

    band(d, 30, 642, 1900, 150, "4 生成、校验、持久化与输出")
    box(d, 56, 672, 560, 100, "synthesize / evidence / 数值结果", "evidence 模式不调用 LLM；llm 模式 DeepSeek 只收问题 + 6–8 条证据窗口 → claims JSON；numeric 直接产出 forecast/compare + artifact；证据不足 → insufficient_evidence", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 636, 672, 400, 100, "validate_citations", "只接受给定 evidence_id · 无效 claim 丢弃 · 无有效 claim → 回退/abstain", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1056, 672, 420, 100, "persist / finalize", "sessions/claims/citations/retrieval_log/receipts/tool_calls；回执写 langsmith_run_id；写 human_reviews 复核状态", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1496, 672, 390, 100, "答案 + 引用 + Artifact", "按问题语言；abstain 说明覆盖/低文本；View Artifact；回执", "plan", title_size=17, body_size=12, tag="目标")
    arrow(d, [(616, 722), (636, 722)], color="#3B73C4")
    arrow(d, [(1036, 722), (1056, 722)], color="#3B73C4")
    arrow(d, [(1476, 722), (1496, 722)], color="#3B73C4")
    arrow(d, [(900, 606), (900, 640), (1250, 640), (1250, 672)], color="#9CA3AF", dashed=True)

    band(d, 30, 808, 1900, 140, "5 State 与当前实现对照")
    box(d, 56, 838, 1000, 100, "State（显式）", "session_id/thread_id · question · scope · mode · filters · subqueries · evidence_ids · claims · artifacts · budget · trace_id · status", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1080, 838, 806, 100, "当前 v0.1（已实现）", "qa.ask：FTS5 → 证据摘录/可选 DeepSeek → claims 校验 → 持久化；trace/verify 独立函数；无 LangGraph/checkpoint/tool allowlist/LangSmith", "part", title_size=17, body_size=12, tag="部分")

    notes(d, 44, 976, [
        ("目标：LangGraph 负责流程/状态/检查点/追踪；节点与工具是确定性的；人工节点经 interrupt/resume 挂起，不自动通过；回执与业务状态写项目 SQLite，checkpoint 只用于执行恢复。", "#4B5563"),
        ("禁止：Runtime 直接读评测真值/整库；LLM 选证据/读未来行/算数值；工具内调用 LLM；静默回退；sealed/评测数据进入任何工具或 trace。", "#6B7280"),
        ("当前 v0.1 的 qa.ask 作为第一个文献子图的基础保留，CLI/HTTP 行为需等价回归；详见 03-runtime-session.md、04-shared-tools.md 与 docs/status.md。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "runtime")


# =====================================================================
# 7. numeric
# =====================================================================
def draw_numeric():
    W, H = 1960, 935
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "数值分析：运行库、as-of 查询、基线/基础模型与显式评分（最终）",
           "作者原表 → science_* → run.query(as-of,delay) → 基线/TSFM 预测与条件比较 → View Artifact → 显式事后评分；真值窗口与运行时隔离")

    band(d, 30, 124, 1900, 150, "1 数据来源与入库")
    box(d, 56, 156, 300, 100, "Weseler/PiperION TXT", "FE_PiperION · Pot_PiperION · ProcParam_PiperION；只读；归档于 E:\\CO2PR\\data\\raw\\weseler-18391326\\", "plan", title_size=16, body_size=12, tag="待导入")
    box(d, 376, 156, 300, 100, "SI / 源表 / 公开数据", "artifact role=source_data；原值/单位/缺失；来源回执", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 696, 156, 340, 100, "run.ingest", "原值不可改 · 显式单位映射 · 缺失不填补 · SHA · 回执", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1056, 156, 470, 100, "science_run / science_source / science_observation", "run_id · study/DOI · 条件/器件/产物 · physical_row · t · raw_value/value/unit · missing · as_of/delay", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1546, 156, 340, 100, "不覆盖原件", "只读作者表；不把运行时长当失效标签；事件/删失显式", "white", title_size=17, body_size=12)
    arrow(d, [(356, 206), (376, 206)], color="#9CA3AF", dashed=True)
    arrow(d, [(676, 206), (696, 206)], color="#3B73C4")
    arrow(d, [(1036, 206), (1056, 206)], color="#3B73C4")
    arrow(d, [(1100, 256), (1100, 282), (280, 282), (280, 320)], color="#3B73C4")

    band(d, 30, 290, 1900, 180, "2 as-of 查询与防泄漏")
    box(d, 56, 320, 400, 130, "run.query(as_of, delay)", "只读 t ≤ as_of − delay 的可见行；校验 delay；不读未来/真值窗口；按 run/论文分组", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 476, 320, 360, 130, "可见历史窗口", "观测/事件/工况；协变量必须 cutoff 可知；归一化只 fit 历史；滑动窗口不跨 run", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 856, 320, 320, 130, "确定性基线", "persistence（末值）· early mean · linear/trend；样本不足 → abstain", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1196, 320, 340, 130, "零样本基础模型", "Chronos 或 TimesFM/Moirai（主用 1 个，其余对照）；必要时 1 个适配器 AdaPTS/TFMAdapter", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1556, 320, 330, 130, "预测 + 回执", "run_id · as_of · delay · horizon · model/version · params · data_hash · 区间（若支持）", "plan", title_size=17, body_size=12, tag="目标")
    arrow(d, [(456, 385), (476, 385)], color="#3B73C4")
    arrow(d, [(836, 385), (856, 385)], color="#3B73C4")
    arrow(d, [(700, 450), (700, 468), (1366, 468), (1366, 450)], color="#3B73C4")
    arrow(d, [(1016, 320), (1016, 304), (1721, 304), (1721, 320)], color="#3B73C4")
    arrow(d, [(1536, 385), (1556, 385)], color="#3B73C4")

    band(d, 30, 486, 1900, 150, "3 比较、工件与评分")
    box(d, 56, 516, 400, 100, "compare.conditions", "同窗逐运行汇总 · 覆盖/网格 · 分布/配对 · 不排名/不因果 · 不夸大显著性", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 476, 516, 400, 100, "output_artifacts + View Artifact", "data 来自工具 · Flint chart_spec · as-of/delay 滑块回调后端重算 · provenance/data_hash", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 896, 516, 400, 100, "forecast.score（显式事后）", "配对实际观测；原预测/裁剪/观测分开；按 horizon/run 报分母", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1316, 516, 570, 100, "指标", "MAE · RMSE · MAPE/sMAPE（慎用）· pinball/coverage（概率）· 方向；分层 horizon/run；报告分母与失败清单", "plan", title_size=17, body_size=12)
    arrow(d, [(456, 566), (476, 566)], color="#3B73C4")
    arrow(d, [(1721, 450), (1721, 475), (1096, 475), (1096, 516)], color="#3B73C4")
    arrow(d, [(1296, 566), (1316, 566)], color="#3B73C4")

    band(d, 30, 652, 1900, 150, "4 真值、评测与边界")
    box(d, 56, 682, 400, 100, "truth_window（隔离）", "t > split 的实际行；仅显式评分读取；不参与预测/调参/检索", "pink", title_size=17, body_size=12, tag="隔离")
    box(d, 476, 682, 340, 100, "sealed 最终测试", "本地 runner · 只评不调参 · 独立目录", "pink", title_size=17, body_size=12, tag="隔离")
    box(d, 836, 682, 340, 100, "对照", "persistence vs early mean vs trend vs TSFM；不预设深度模型优越", "plan", title_size=17, body_size=12)
    box(d, 1196, 682, 340, 100, "语料依据", "F0631/F0590/F0598/F0662 等；F0184/F0110/F0030 领域参考；F0588/F0664 不直接迁移", "white", title_size=17, body_size=12)
    box(d, 1556, 682, 330, 100, "LangSmith dev", "trace/实验/看板；不读 sealed；只发必要片段", "ext", title_size=17, body_size=12, tag="复用")
    arrow(d, [(256, 682), (256, 660), (1096, 660), (1096, 616)], color="#BE185D", dashed=True)
    arrow(d, [(1400, 616), (1400, 650), (646, 650), (646, 682)], color="#9CA3AF", dashed=True)

    notes(d, 44, 835, [
        ("隔离：as-of/delay 决定可见输入；预测函数不能读取 t > as_of − delay 的行；真值只在 forecast.score 中显式读取且不参与预测/调参；sealed 只在最终测试由本地 runner 读取。", "#4B5563"),
        ("研究口径：原值不覆盖、缺失不补、单位显式、不把运行时长当失效标签；按研究/运行分组与时间切分；基线优先，复杂模型只作对照；无 CO2RR 预训练时序模型，电池/RUL 结果不直接迁移。", "#6B7280"),
        ("当前本仓库尚未实现数值模块（对照见 docs/status.md）；本机 Weseler/PiperION 作者 TXT 只读可导入；旧仓库 run_store/forecasting 仅归档参考。详见 05-numeric-analysis.md。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "numeric")

# =====================================================================
# 8. evaluation
# =====================================================================
def draw_evaluation():
    W, H = 1960, 1060
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "独立评测与封存真值（最终）",
           "开发集用 LangSmith experiments + Ragas + 自定义 evaluator 反复回归；最终测试用本地 sealed truth + 本地 runner，只评一次、只评不调参")

    band(d, 40, 124, 1160, 480, "A 开发集：LangSmith，可反复运行")
    box(d, 60, 160, 340, 120, "evals/dev 冻结问题", "30–50 条中的 dev 子集；单篇事实/机制/跨篇/数值-时长/无据/低文本/表格；答案要点 + 必引证据 + 禁止结论 + abstain 标签", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 420, 160, 360, 120, "LangGraph 评测运行", "同一 graph；候选/证据/回执全记录；可回放", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 800, 160, 400, 120, "LangSmith experiments / trace", "dataset · experiment · 节点/工具/检索/模型 I/O；只放 dev", "ext", title_size=17, body_size=12, tag="复用")
    box(d, 60, 310, 360, 130, "Ragas", "faithfulness · context precision · context recall；judge model/prompt 版本记录", "ext", title_size=17, body_size=12, tag="复用")
    box(d, 440, 310, 360, 130, "自定义 evaluator", "citation support · abstain · scope · trace 完整性 · verify 通过率", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 820, 310, 380, 130, "数值 / 防泄漏 evaluator", "MAE/RMSE/pinball/coverage · baseline lift · as-of/delay 泄漏检查", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 60, 470, 520, 95, "开发报告", "指标 + 分母 + 失败清单 + 消融（hybrid vs BM25、rerank on/off、evidence vs LLM、TSFM vs baselines）", "plan", title_size=17, body_size=12)
    box(d, 600, 470, 600, 95, "迭代循环（只依据 dev）", "改 chunk/检索/rerank/prompt/模型 → 回归 dev；sealed 不参与", "plan", title_size=17, body_size=12)
    arrow(d, [(400, 220), (420, 220)], color="#3B73C4")
    arrow(d, [(780, 220), (800, 220)], color="#3B73C4")
    arrow(d, [(1000, 280), (1000, 292), (240, 292), (240, 310)], color="#3B73C4")
    arrow(d, [(1000, 292), (620, 292), (620, 310)], color="#3B73C4")
    arrow(d, [(1000, 292), (1000, 310)], color="#3B73C4")
    for x in (240, 620, 1000):
        arrow(d, [(x, 440), (x, 470)], color="#3B73C4")

    band(d, 1240, 124, 680, 480, "B 封存真值：本地隔离，最终只评一次")
    box(d, 1260, 160, 300, 120, "evals/sealed 真值/标注", "独立受保护目录 · 哈希固定 · 运行时/检索/模型/LangSmith 不可读", "pink", title_size=17, body_size=12, tag="隔离")
    box(d, 1580, 160, 320, 120, "本地 sealed runner", "读取 sealed + 运行结果；只输出指标/回执；不写回运行时库", "pink", title_size=17, body_size=12, tag="隔离")
    box(d, 1260, 310, 300, 110, "候选结果/回执导出", "从最终运行导出 predictions 与 evidence；不含 sealed", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1580, 310, 320, 110, "最终一次性报告", "指标 + 分母 + 失败清单；不用于调参", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1260, 470, 640, 85, "防泄漏规则", "sealed 不进 prompt/索引/LangSmith；测试集只评不调参；候选结果不含真值；只跑一次", "pink", title_size=17, body_size=12, tag="隔离")
    arrow(d, [(1560, 220), (1580, 220)], color="#BE185D")
    arrow(d, [(1740, 280), (1740, 310)], color="#BE185D")
    arrow(d, [(1410, 310), (1410, 296), (1660, 296), (1660, 280)], color="#9CA3AF", dashed=True)
    for yy in range(128, 604, 16):
        d.line([(1218, yy), (1218, yy + 8)], fill="#BE185D", width=3)
    d.text((1105, 608), "隔离边界：运行时/检索/模型/LangSmith 不可读 sealed", font=font(12, True), fill="#BE185D")

    band(d, 40, 630, 1880, 260, "C 评测协议与指标（统一口径）")
    box(d, 60, 664, 360, 200, "30–50 条冻结问题", "单篇事实/机制/跨篇比较/数值-时长约束/无据-超范围/低文本-OCR/表格-图注-SI；标注答案要点、必引证据 paper/page/quote、可接受引用、禁止结论、abstain；冻结哈希；dev/sealed 划分", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 440, 664, 440, 200, "RAG 指标", "检索：Recall@k / MRR / nDCG / context precision / recall / 每篇覆盖；引用：citation support precision/recall、quote/verify 通过、无效引用率；答案：要点正确率、faithfulness、abstain 正确率、scope、过度概括；系统：trace 完整性、延迟、成本、回退率", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 900, 664, 400, 200, "数值指标", "MAE / RMSE / MAPE / sMAPE（慎用）/ pinball / coverage；按 horizon/run；baseline lift；as-of/delay 泄漏检查；compare 正确性", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1320, 664, 580, 200, "判定与复现", "分母/失败清单必须公开；LLM-as-judge 只辅助 + 人工抽查；judge model/prompt/版本/seed 记录；测试集只评不调参；LangSmith 云端（毕设）只放 dev，自托管 Langfuse 备选；只发必要片段，不发整篇 PDF/sealed", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 40, 905, 1880, 76, "当前 v0.1（已实现 / 未实现）", "已实现：7 个单元测试 + 手工 verify；未实现：冻结问题集/真值/标注、LangSmith/Ragas/sealed、自动化 evaluator。目标见 07-evaluation.md 与 docs/status.md。", "part", title_size=16, body_size=12, tag="部分")

    notes(d, 44, 1000, [
        ("评测协议：每次改 chunk/检索/rerank/prompt/模型 → dev 回归；sealed 只在最终跑一次；报告含分母、失败清单与运行版本；测试集只评不调参。", "#4B5563"),
        ("观测边界：LangSmith 做 trace/实验/看板；本地 receipts/evidence chain 是权威；sealed 不进 LangSmith；LLM-as-judge 仅辅助。详见 07-evaluation.md。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "evaluation")


# =====================================================================
# 9. artifacts
# =====================================================================
def draw_artifacts():
    W, H = 1960, 940
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "View Artifact：确定性数据 → JSON 契约 → 前端渲染与交互（最终）",
           "data 只来自确定性工具；LLM 只写 chart_spec/标题/注释；图表用 microsoft/flint-chart；as-of/筛选回调后端重算；导出与 provenance 绑定")

    band(d, 30, 124, 1900, 140, "1 数据来源（确定性工具，04）")
    box(d, 56, 152, 300, 100, "evidence.search/read", "证据 6–8 条 · evidence_span", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 376, 152, 300, 100, "run.query(as-of,delay)", "可见观测行；不含未来/真值", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 696, 152, 300, 100, "forecast.* / compare.*", "基线/TSFM 预测 · 条件比较", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1016, 152, 300, 100, "parse.* / 表格/图注", "表格/图注/单元格坐标", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1336, 152, 300, 100, "artifact.create/validate", "schema 校验 · data_hash · provenance", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1656, 152, 230, 100, "LLM 不产出 data", "只写 chart_spec/标题/注释", "pink", title_size=15, body_size=12, tag="边界")
    for x in (206, 526, 846, 1166, 1486):
        arrow(d, [(x, 252), (x, 274)], color="#3B73C4")
    arrow(d, [(206, 274), (1486, 274)], color="#3B73C4")
    arrow(d, [(506, 274), (506, 314)], color="#3B73C4")
    arrow(d, [(1191, 274), (1191, 314)], color="#3B73C4")

    band(d, 30, 284, 1900, 180, "2 View Artifact JSON 与 output_artifacts")
    box(d, 56, 314, 900, 140, "View Artifact JSON 契约", "artifact_id · type(chart/table/form/timeline/evidence/digitized_*) · schema_version · title · data{...} · spec{flint chart_spec...} · provenance{tool,tool_version,run_ids,params,data_hash,flint_version,receipt_id,langsmith_run_id} · interactive{controls} · evidence_ids · warnings", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 976, 314, 430, 140, "output_artifacts 表", "存 JSON + data_hash + 版本；可重算/校验；修订保留；不是事实源", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1426, 314, 460, 140, "校验与修订", "schema · data_hash 可重算 · 版本/修订；数据/参数缺失 → 校验失败；导出可回验", "plan", title_size=17, body_size=12, tag="目标")
    arrow(d, [(506, 454), (506, 468)], color="#3B73C4")
    arrow(d, [(300, 468), (1781, 468)], color="#3B73C4")
    for x in (300, 616, 916, 1216, 1516, 1781):
        arrow(d, [(x, 468), (x, 508)], color="#3B73C4")

    band(d, 30, 478, 1900, 170, "3 渲染（Open Notebook ArtifactRenderer）")
    box(d, 56, 508, 400, 130, "chart → Flint <FlintChart>", "52 图 / 5 后端（Vega-Lite/ECharts/Chart.js/Plotly/Excel）· 14 主题 / 23 交互 · PNG/SVG/native spec；薄包装，先不 fork", "ext", title_size=17, body_size=12, tag="复用")
    box(d, 476, 508, 280, 130, "table", "列 schema · 单位 · 缺失 · 单元格来源 · React 表格", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 776, 508, 280, 130, "form", "JSON Schema · 人工核验/纠错/参数确认 → human_reviews", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1076, 508, 280, 130, "timeline", "事件/采样/失效时刻 · 时间线", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1376, 508, 280, 130, "evidence", "claim/citation 卡片 · 原文片段 · 页码/锚点", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1676, 508, 210, 130, "digitized_*", "表格/曲线数字化 · 原图/校准/误差/审核", "plan", title_size=16, body_size=12, tag="目标")
    arrow(d, [(256, 638), (256, 692)], color="#3B73C4")
    arrow(d, [(300, 638), (300, 658), (646, 654), (646, 692)], color="#BE185D", dashed=True)
    arrow(d, [(916, 638), (916, 654), (1406, 654), (1406, 692)], color="#BE185D", dashed=True)

    band(d, 30, 662, 1900, 150, "4 交互、导出与边界")
    box(d, 56, 692, 360, 110, "视图交互（Flint 语义事件）", "hover / brush / legend / zoom 仅本地视图，非权威数值", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 436, 692, 420, 110, "as-of/delay/筛选/切换条件", "回调后端工具重算 → 新 revision/artifact；前端不自行计算权威值", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 876, 692, 360, 110, "导出", "PNG/SVG/CSV/JSON + provenance sidecar；同一 data_hash 可校验", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1256, 692, 300, 110, "人工复核", "表单提交 → human_reviews · verdict/dispute · reviewer/time", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1576, 692, 310, 110, "边界", "Flint 渲染/LangSmith/Open Notebook 不是事实源；事实在 output_artifacts/provenance；digitized 不是原始观测", "white", title_size=17, body_size=12)

    notes(d, 44, 845, [
        ("当前 v0.1（未实现）：无 output_artifacts / ArtifactRenderer / Flint；只有日志、报告、截图与临时单页 Web。目标见 09-view-artifacts.md 与 docs/status.md。", "#4B5563"),
        ("边界：data 必须来自确定性工具；LLM 只写 chart_spec/注释；Flint 渲染不是事实源；as-of 等权威交互回调后端重算并保留 revision。", "#6B7280"),
        ("digitized_*：原图区域、坐标校准、点/误差、审核人、人工确认；不是原始观测；图内数值不靠 OCR 猜；导出必须带 provenance。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "artifacts")


# =====================================================================
# 10. data
# =====================================================================
def draw_data():
    W, H = 1960, 1180
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    header(d, W, "数据与存储：事实源、派生层、独立库与访问边界（目标 v2）",
           "SQLite 项目库 + FTS5 + FAISS + 原件文件系统 + 独立 checkpoint + 独立 sealed；事实/派生/非事实源边界明确；当前 v0.1 为 11 张常规表 + FTS5 虚表 chunks_fts")

    band(d, 30, 124, 1240, 520, "A 事实源：SQLite 项目库（data/notebook.sqlite）+ 原件文件")
    box(d, 56, 160, 570, 100, "sources · artifacts · artifact_source", "来源/metadata · 原件 SHA/role/kind/version/license/source_ref · 只引用不复制", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 56, 272, 570, 100, "parse_versions · parse_units", "parser/model/config/覆盖率/OCR · section/paragraph/table/table_cell/figure_caption/equation · bbox/page/section_path", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 56, 384, 570, 100, "evidence_span · sessions · claims · citations", "quote/page/char/bbox/quote_hash · thread_id=session_id · claims↔evidence_ids", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 56, 496, 570, 100, "retrieval_log · receipts · tool_calls · human_reviews", "候选/分数 · 回执/参数/哈希/langsmith_run_id · 人工复核 verdict/time", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 656, 160, 590, 100, "science_run · science_source · science_observation", "run/source/单位/原值/规范值/缺失/as_of/delay/事件", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 656, 272, 590, 100, "output_artifacts", "type/schema_version/data/spec/provenance/data_hash · 可校验/可修订", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 656, 384, 590, 100, "meta", "schema_version · 构建/迁移版本 · 语料统计快照", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 656, 496, 590, 100, "原件文件系统（只读引用）", "Zotero 路径 · data/sources/<sha>.pdf · SI/源表；SHA-256 复核；不存 BLOB", "part", title_size=17, body_size=12, tag="部分")
    arrow(d, [(1270, 400), (1290, 400)], color="#3B73C4")

    band(d, 1290, 124, 640, 520, "B 派生可重建（不作事实源）")
    box(d, 1310, 160, 600, 110, "pages · chunks", "由 parse_units 生成；结构 chunk 250–450 词；可删可重建；引用仍回 parse_units/evidence_span", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1310, 290, 600, 110, "chunks_fts", "SQLite FTS5 BM25；sparse 候选；重建不改变事实", "part", title_size=17, body_size=12, tag="部分")
    box(d, 1310, 420, 600, 110, "chunk_embeddings + FAISS", "bge-m3 1024d；模型/版本/维度/vector_id；可重建", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1310, 550, 600, 70, "重建说明", "重建不改变事实；版本入库；校验重建前后 evidence_span 可回查", "white", title_size=15, body_size=11)

    band(d, 30, 664, 1900, 260, "C 独立库 / 外部（非事实源）")
    box(d, 56, 700, 360, 140, "LangGraph checkpoint", "data/langgraph-checkpoints.sqlite；thread_id=session_id；执行状态/恢复/中断；非业务真值", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 436, 700, 360, 140, "sealed truth / 人工标注", "evals/sealed；独立受保护；运行时/检索/模型/LangSmith 不可读；只评不调参", "pink", title_size=17, body_size=12, tag="隔离")
    box(d, 816, 700, 360, 140, "LangSmith", "trace/dev experiments；非事实源；只发必要片段", "ext", title_size=17, body_size=12, tag="复用")
    box(d, 1196, 700, 340, 140, "Open Notebook", "仅 UI；自带 RAG/向量库/DB 不作事实源", "ext", title_size=17, body_size=12, tag="二开")
    box(d, 1556, 700, 330, 140, "Flint", "渲染层；不存权威数据；导出带 provenance", "ext", title_size=17, body_size=12, tag="复用")

    band(d, 30, 944, 1900, 140, "D 访问边界与不变式")
    box(d, 56, 978, 580, 90, "读写边界", "读项目库/原件副本；写会话/证据/回执/output_artifacts；只读 Zotero/原件；不读 sealed", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 656, 978, 580, 90, "不变式", "重解析新增版本；证据/回执 append-only；SHA/哈希；不存 PDF BLOB；FK/枚举", "plan", title_size=17, body_size=12, tag="目标")
    box(d, 1256, 978, 650, 90, "迁移 / 备份 / 回滚", "v0.1 11 常规表 + FTS → v2 22 表增量迁移；备份/回滚校验；WAL；不破坏现有语料", "plan", title_size=17, body_size=12, tag="目标")

    notes(d, 44, 1115, [
        ("当前 v0.1：11 张常规表（meta + sources/artifacts/parse_versions/pages/chunks/sessions/claims/citations/retrieval_log/receipts）+ FTS5 虚表 chunks_fts；缺 artifact_source/parse_units/evidence_span/chunk_embeddings/science_*/output_artifacts/tool_calls/human_reviews 等。", "#4B5563"),
        ("事实源：原件（SHA-256）+ SQLite 事实记录；派生可重建：FTS5/FAISS/pages/chunks；非事实源：LangSmith、checkpoint、Open Notebook、Flint 渲染。", "#6B7280"),
        ("边界：sealed 不入运行时可见存储；Zotero/原件只读；不存 PDF BLOB；迁移/备份/回滚见 08-data-and-contracts.md 与 docs/status.md。", "#87938B"),
    ], size=13, gap=24, maxw=1870)
    save(img, "data")


def main():
    names = sys.argv[1:] or ["overall", "functions", "interaction", "literature-evidence", "rag",
                             "runtime", "numeric", "evaluation", "artifacts", "data"]
    for name in names:
        fn = globals().get("draw_" + name.replace("-", "_"))
        if fn is None:
            print("skipped (not written yet):", name)
            continue
        fn()
        print("wrote", name + ".png")


if __name__ == "__main__":
    main()