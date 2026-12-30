# -*- coding: utf-8 -*-
"""Generate architecture diagrams for CO2PR Notebook (Pillow; run from repo root)."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import math

FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"
OUT = Path(__file__).resolve().parent.parent / "docs" / "architecture" / "diagrams"
OUT.mkdir(parents=True, exist_ok=True)

STYLES = {
    "done":  dict(fill="#E7F5EC", line="#2E8B57", title="#14532D", text="#1F3D2B"),
    "part":  dict(fill="#FFF6E5", line="#C98A1B", title="#7A4B00", text="#6B4A12"),
    "plan":  dict(fill="#F3F4F6", line="#9CA3AF", title="#4B5563", text="#6B7280"),
    "ext":   dict(fill="#EAF2FD", line="#3B73C4", title="#1E3A8A", text="#1F3A5F"),
    "pink":  dict(fill="#FDF2F8", line="#BE185D", title="#831843", text="#7A1F4B"),
    "white": dict(fill="#FFFFFF", line="#374151", title="#111827", text="#374151"),
    "band":  dict(fill="#FBFCFD", line="#DCE3DD", title="#374151", text="#374151"),
}

def font(sz, b=False): return ImageFont.truetype(FB if b else FR, sz)

def wrap(d, text, fnt, maxw):
    lines, cur = [], ""
    for ch in text:
        if ch == "\n": lines.append(cur); cur = ""; continue
        if d.textlength(cur + ch, font=fnt) > maxw and cur:
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    return lines

def box(d, x, y, w, h, title, body="", style="done", title_size=20, body_size=15, tag=""):
    s = STYLES[style]
    d.rounded_rectangle((x, y, x + w, y + h), radius=14, fill=s["fill"], outline=s["line"], width=3)
    pad = 16
    tf = font(title_size, True)
    maxw = w - 2 * pad
    if tag:
        tgf = font(13, True); tgw = d.textlength(tag, font=tgf) + 14
        d.rounded_rectangle((x + w - pad - tgw, y + 10, x + w - pad, y + 31), radius=7, fill=s["line"])
        d.text((x + w - pad - tgw + 7, y + 12), tag, font=tgf, fill="white")
        maxw = w - 2 * pad - tgw - 8
    ty = y + 10
    for ln in wrap(d, title, tf, maxw)[:2]:
        d.text((x + pad, ty), ln, font=tf, fill=s["title"]); ty += title_size + 6
    by = ty + 2
    bf = font(body_size)
    for ln in wrap(d, body, bf, w - 2 * pad):
        if by + body_size > y + h - 5: break
        d.text((x + pad, by), ln, font=bf, fill=s["text"]); by += body_size + 7

def arrow(d, pts, color="#4B5563", width=4, head=12, dashed=False, label=None, lpos=None, lsize=13):
    for a, b in zip(pts[:-1], pts[1:]):
        if dashed:
            seg = math.hypot(b[0]-a[0], b[1]-a[1]); n = max(1, int(seg // 12))
            for i in range(0, n, 2):
                t0=i/n; t1=min(1,(i+1)/n)
                d.line([(a[0]+(b[0]-a[0])*t0, a[1]+(b[1]-a[1])*t0), (a[0]+(b[0]-a[0])*t1, a[1]+(b[1]-a[1])*t1)], fill=color, width=width)
        else:
            d.line([a, b], fill=color, width=width)
    (x1,y1),(x2,y2)=pts[-2],pts[-1]
    ang=math.atan2(y2-y1,x2-x1)
    d.polygon([(x2,y2),(x2-head*math.cos(ang-0.42), y2-head*math.sin(ang-0.42)),(x2-head*math.cos(ang+0.42), y2-head*math.sin(ang+0.42))], fill=color)
    if label:
        lf=font(lsize); lx,ly=lpos or ((x1+x2)/2, (y1+y2)/2-20)
        tw=d.textlength(label,font=lf)
        d.rectangle((lx-3,ly-1,lx+tw+3,ly+lsize+3), fill="#FBFCFD")
        d.text((lx,ly),label,font=lf,fill="#374151")

def header(d, w, title, subtitle):
    d.text((44, 24), title, font=font(36, True), fill="#111827")
    d.text((44, 78), subtitle, font=font(17), fill="#6B7280")
    d.line([(44, 112), (w - 44, 112)], fill="#E2E8E3", width=2)

def band(d, x, y, w, h, label):
    d.rounded_rectangle((x, y, x + w, y + h), radius=14, fill="#FBFCFD", outline="#E2E8E3", width=2)
    d.text((x + 14, y + 8), label, font=font(17, True), fill="#6B7280")

# ---------------- overall ----------------
def draw_overall():
    W, H = 1880, 1120
    img = Image.new("RGB", (W, H), "#FBFCFD"); d = ImageDraw.Draw(img)
    header(d, W, "CO2PR Agent 整体架构（现状 + 目标）", "入口 → 单一 Runtime/会话 → 功能服务 → 共用本地工具 → 数据/存储 → 结果/回执/出处 → 独立评测  ·  已实现 部分/雏形 规划 · 2026-12-31")
    # status legend is in the subtitle and box tags

    # L1
    band(d, 30, 126, 1820, 108, "L1 交互与入口（D）")
    box(d, 56, 152, 320, 66, "CLI · co2pr_nb", "init / import-zotero / add / ask / trace / verify / serve", "done", title_size=18, body_size=13)
    box(d, 410, 152, 360, 66, "本地 Web 工作台", "文献库 · 范围 · 提问 · 引用卡片 · 原文跳转 · 核验", "done", title_size=18, body_size=13)
    box(d, 804, 152, 280, 66, "后续 HTTP API / MCP", "复用同一 Runtime 契约", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1118, 152, 300, 66, "其他工作台 / 自动化", "只做客户端，不含业务逻辑", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1452, 152, 370, 66, "入口约束", "不上传整篇 PDF 给模型 · 本地单用户 · 不直接读 SQLite/评测真值", "white", title_size=17, body_size=12)

    # L2
    band(d, 30, 252, 1820, 190, "L2 单一 Runtime 与会话（E）")
    box(d, 56, 288, 290, 126, "Session Manager", "session_id · 问题/范围/模式\n预算 · 状态机 · 结果持久化\n（当前：qa.ask 薄实现）", "part", title_size=19, body_size=14, tag="部分")
    box(d, 384, 288, 320, 126, "Router / 执行器", "显式 mode 优先；未来意图识别/规划\nliterature.ask 已实现 / trend·compare 规划\n不直接检索/不直接算", "part", title_size=19, body_size=14, tag="部分")
    box(d, 742, 288, 300, 126, "Tool Dispatcher", "工具注册表 · allowlist\nschema · 预算/超时 · 调用回执\n（当前：函数直调）", "part", title_size=19, body_size=14, tag="部分")
    box(d, 1080, 288, 320, 126, "Model Gateway（可选）", "DeepSeek · 只给证据窗口\nJSON/evidence_id 校验 · 回退\n不读整库/真值", "part", title_size=19, body_size=14, tag="部分")
    box(d, 1438, 288, 384, 126, "Context / Memory", "工作上下文：问题/范围/证据/工具输出\n会话状态 + 持久回执/标注\n跨会话记忆/子任务/检查点 规划", "part", title_size=19, body_size=14, tag="部分")

    # L3
    band(d, 30, 468, 1820, 196, "L3 功能服务")
    box(d, 56, 500, 410, 136, "文献证据服务（02）", "Zotero 导入 · 版本化解析 · FTS5\n检索/重排 · 证据摘录 · 可选 LLM 归纳\n范围/引用绑定/回退", "done", title_size=19, body_size=14, tag="已实现")
    box(d, 494, 500, 410, 136, "数值分析服务（05）", "运行/观测库 · 趋势预测\n条件比较 · 评分 · 图表\n严格 as-of/delay 防泄漏", "plan", title_size=19, body_size=14, tag="规划")
    box(d, 932, 500, 410, 136, "寻踪与核验（06）", "trace：claim→…→原件 SHA→来源\nverify：重算哈希 + 重读/重抽页\n回执 · 版本固定", "done", title_size=19, body_size=14, tag="文献已实现")
    box(d, 1370, 500, 452, 136, "独立评测（07）", "封存真值 L + 人工标注\n冻结问题/任务 · 指标 · 对照\n只读导出结果，不读可变运行时库", "plan", title_size=19, body_size=14, tag="规划")

    # L4
    band(d, 30, 688, 1820, 128, "L4 共用的本地工具（I）")
    box(d, 56, 718, 560, 78, "source.* / evidence.* / provenance.*", "导入 · 解析 · 检索 · 摘录 · 核验 · 出处链  已实现/部分 已有函数，统一契约/注册表待建", "part", title_size=18, body_size=13, tag="部分")
    box(d, 644, 718, 560, 78, "run.* / forecast.* / compare.* / chart.*", "运行入库/查询 · 趋势 · 比较 · 评分 · 图表  规划 规划", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1232, 718, 590, 78, "receipt / export · eval.*", "回执导出 · 评测数据/运行/指标 规划 规划\n（eval 独立服务，不经 Runtime 读真值）", "plan", title_size=18, body_size=13, tag="规划")

    # L5
    band(d, 30, 840, 1820, 150, "L5 数据与存储（C）")
    box(d, 56, 872, 520, 96, "SQLite 项目库 data/notebook.sqlite", "sources / artifacts / parse_versions / pages / chunks / chunks_fts\nsessions / claims / citations / retrieval_log / receipts\nscience_run / observation（规划） · FTS5", "part", title_size=18, body_size=13, tag="文献已实现")
    box(d, 604, 872, 360, 96, "原件文件（只读）", "Zotero 存储路径（不复制）\ndata/sources/<sha>.pdf（上传副本）\n读时/核验时 SHA-256 复核", "done", title_size=18, body_size=13)
    box(d, 992, 872, 360, 96, "封存真值 / 人工标注", "独立受保护存储（evals/sealed）\n哈希固定 · 版本化\n运行时/检索/模型不可读", "pink", title_size=18, body_size=13, tag="规划")
    box(d, 1380, 872, 442, 96, "外部只读 / 可选", "Zotero SQLite（immutable 只读）\nDeepSeek API（可选，仅最小证据窗口）\n未来数据源（显式适配器）", "ext", title_size=18, body_size=13)

    # arrows (only main relationships; avoid crossing boxes)
    arrow(d, [(216, 218), (216, 288)], color="#3B73C4")
    arrow(d, [(590, 218), (590, 266), (300, 266), (300, 288)], color="#3B73C4")
    arrow(d, [(346, 350), (384, 350)], color="#4B5563")
    arrow(d, [(430, 414), (310, 500)], color="#9CA3AF", dashed=True)
    arrow(d, [(650, 414), (650, 500)], color="#9CA3AF", dashed=True)
    arrow(d, [(260, 636), (260, 718)], color="#2E8B57")
    arrow(d, [(700, 636), (700, 718)], color="#9CA3AF", dashed=True)
    arrow(d, [(932, 636), (932, 700), (330, 700), (330, 718)], color="#2E8B57", dashed=True)
    arrow(d, [(1600, 636), (1600, 718)], color="#9CA3AF", dashed=True)
    arrow(d, [(260, 796), (260, 872)], color="#2E8B57")
    arrow(d, [(520, 796), (700, 872)], color="#9CA3AF", dashed=True)
    arrow(d, [(760, 796), (470, 872)], color="#9CA3AF", dashed=True)
    arrow(d, [(1400, 796), (1180, 872)], color="#BE185D", dashed=True)

    # notes
    d.text((44, 1008), "说明：当前已跑通的是 L1 CLI/Web → L2 文献问答薄运行时 → L3 文献证据 → L4 文献/追溯函数 → L5 文献库/原件。L2 通用 Runtime、L3 数值/评测、L4 数值/图表工具、L5 运行/评测表均为规划。", font=font(14), fill="#4B5563")
    d.text((44, 1034), "关键约束：原件只读+SHA；模型只归纳证据窗口；不读评测真值；回执/版本固定；不把规划写成已实现。详见 docs/architecture/overall.md。", font=font(14), fill="#6B7280")
    img.save(OUT / "overall.png")

# ---------------- functions ----------------
def draw_functions():
    W, H = 1840, 940
    img = Image.new("RGB", (W, H), "#FBFCFD"); d = ImageDraw.Draw(img)
    header(d, W, "功能架构总览（A–L 与当前状态）", "对应 docs/architecture/functional/01–08；颜色：绿=已实现，琥珀=部分/雏形，灰=规划；括号为功能文档编号")
    # A B C
    box(d, 56, 150, 270, 108, "A 输入", "上传正文/SI/原表 · Zotero 导入\n（01 交互 / 02 文献）", "done", title_size=20, body_size=14, tag="已实现")
    box(d, 380, 150, 330, 108, "B 原件、来源与版本化解析", "SHA 复核 · Poppler 页/块\nparse_version · 低文本页标记\n（02 文献）", "done", title_size=19, body_size=14, tag="已实现")
    box(d, 764, 150, 340, 108, "C SQLite：文献 / 运行 / 证据", "文献/解析/证据/会话/回执 已实现\n运行/观测 规划（05/08）\nFTS5 · 版本固定", "part", title_size=19, body_size=14, tag="部分")
    # D E F G H
    box(d, 56, 340, 270, 104, "D CLI / 后续工作台", "CLI + 本地 Web 已实现\nHTTP API/MCP 规划（01）", "done", title_size=20, body_size=14, tag="已实现")
    box(d, 380, 340, 330, 104, "E 单一 Runtime 与会话", "session/scope/budget\n路由 · 工具调度 · 记忆\n当前薄运行时（03）", "part", title_size=19, body_size=14, tag="部分")
    box(d, 764, 300, 300, 82, "F 趋势预测", "as-of/delay · 基线优先\n回执 · 不读未来行（05）", "plan", title_size=19, body_size=13, tag="规划")
    box(d, 764, 396, 300, 82, "G 条件比较", "同窗汇总 · 覆盖/网格\n不排名/不因果（05）", "plan", title_size=19, body_size=13, tag="规划")
    box(d, 764, 492, 300, 92, "H 文献问答", "范围 → FTS5 → 证据 → 摘要/归纳\nclaims 绑定 evidence_id（02）", "done", title_size=19, body_size=13, tag="已实现")
    # I
    box(d, 1120, 300, 300, 284, "I 共用的本地工具", "source.* / evidence.*\nprovenance.*  已实现/部分\nrun.* / forecast.* / compare.*\nchart.* / receipt.*  规划\n契约：allowlist · schema · 回执\n（04 工具）", "part", title_size=21, body_size=14, tag="部分")
    # J
    box(d, 1470, 330, 310, 160, "J 结果、回执与出处", "答案/claims/citations/receipts\n trace：claim → chunk → parse\n→ SHA → 来源；verify 重算（06）\n数值/图表/评测回执为规划", "part", title_size=19, body_size=13, tag="文献已实现")
    # K L
    box(d, 1470, 560, 310, 132, "K 独立评测", "冻结问题/任务 · 指标\n只读导出结果/回执\n不读可变运行时库（07）", "plan", title_size=20, body_size=13, tag="规划")
    box(d, 1080, 600, 300, 92, "L 封存真值与人工标注", "独立受保护目录/库\n哈希固定 · 运行时不可读\n（07 评测）", "pink", title_size=19, body_size=13, tag="规划")

    arrow(d, [(326, 204), (380, 204)], color="#3B73C4")
    arrow(d, [(710, 204), (764, 204)], color="#3B73C4")
    arrow(d, [(326, 392), (380, 392)], color="#3B73C4")
    arrow(d, [(710, 392), (764, 392)], color="#3B73C4", dashed=True)
    arrow(d, [(710, 370), (764, 340)], color="#9CA3AF", dashed=True)
    arrow(d, [(710, 400), (764, 436)], color="#9CA3AF", dashed=True)
    arrow(d, [(710, 420), (764, 520)], color="#9CA3AF", dashed=True)
    arrow(d, [(1064, 340), (1120, 380)], color="#9CA3AF", dashed=True)
    arrow(d, [(1064, 436), (1120, 450)], color="#9CA3AF", dashed=True)
    arrow(d, [(1064, 530), (1120, 520)], color="#9CA3AF", dashed=True)
    arrow(d, [(1104, 204), (1120, 250), (1120, 300)], color="#C98A1B", dashed=True)
    arrow(d, [(1270, 300), (1270, 240), (1600, 240), (1600, 330)], color="#4B5563")
    arrow(d, [(1420, 420), (1470, 420)], color="#2E8B57")
    arrow(d, [(1600, 490), (1600, 560)], color="#4B5563", dashed=True)
    arrow(d, [(1380, 646), (1470, 646)], color="#BE185D", dashed=True)
    d.text((56, 770), "说明：当前真正完成的是 文献证据闭环（A/B/C 文献部分 → H → J 文献链）与 CLI/Web 入口；数值（F/G）、评测（K/L）、通用 Runtime（E 的编排/工具调度/记忆）仍是规划。", font=font(15), fill="#4B5563")
    d.text((56, 798), "数据边界：原始文献只读；Zotero 不写；评测真值运行时不可读；不把整篇 PDF 交给模型；回执/版本固定。各功能契约见 01–08 文档。", font=font(15), fill="#6B7280")
    d.text((56, 840), "图源：docs/architecture/functional/*.md；整体分层见 overall.png / overall.md。", font=font(13), fill="#87938b")
    img.save(OUT / "functions.png")

# ---------------- runtime ----------------
def draw_runtime():
    W, H = 1840, 940
    img = Image.new("RGB", (W, H), "#FBFCFD"); d = ImageDraw.Draw(img)
    header(d, W, "Runtime 与会话（E）— 当前 部分 / 目标", "入口统一 → Session Manager → Router → 功能执行器 → Tool Dispatcher → 工具/数据；模型网关只在证据窗口上工作；状态/回执持久化")
    box(d, 44, 150, 250, 92, "入口（D）", "CLI / Web / 后续 API\nquestion · scope · mode", "done", title_size=19, body_size=13)
    box(d, 344, 150, 320, 92, "Session Manager", "创建 session · 范围 · 模式\n预算 · 状态机 · 结果持久化", "part", title_size=19, body_size=13, tag="部分")
    box(d, 714, 150, 330, 92, "Router / 执行器选择", "显式 mode 优先；未来意图/规划\nliterature.ask · trend · compare", "part", title_size=19, body_size=13, tag="部分")
    box(d, 1100, 120, 300, 86, "Literature Executor", "证据检索/摘录/归纳/引用校验\nmodel=evidence|llm|auto", "done", title_size=18, body_size=13, tag="已实现")
    box(d, 1100, 238, 300, 86, "Numeric Executor", "as-of/delay 查询 → 趋势/比较\n评分只在显式事后", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1460, 150, 320, 92, "Tool Dispatcher", "allowlist · schema · 预算/超时\n工具级回执（当前直调）", "part", title_size=19, body_size=13, tag="部分")
    box(d, 1460, 300, 320, 110, "共用本地工具", "evidence.* · provenance.* 已实现/部分\nrun.* · forecast.* 规划\n只读 DB/原件；无隐藏网络", "part", title_size=18, body_size=13, tag="部分")
    box(d, 1460, 470, 320, 100, "数据层（C）", "SQLite 项目库 · 原件只读\n评测真值不可读（隔离）", "part", title_size=18, body_size=13)
    box(d, 1100, 470, 300, 100, "Model Gateway（可选）", "DeepSeek · 只发证据窗口\nJSON/evidence_id 校验 · 失败回退", "part", title_size=18, body_size=13, tag="部分")
    box(d, 714, 470, 330, 120, "持久化与回执", "sessions / claims / citations\nretrieval_log / receipts\n（tool_calls / checkpoints 规划）", "part", title_size=18, body_size=13, tag="部分")
    box(d, 344, 330, 320, 100, "Context / Memory", "工作上下文：问题/范围/证据窗口\n会话状态 + 持久回执/标注\n跨会话记忆/子任务 规划", "part", title_size=18, body_size=13, tag="部分")
    box(d, 44, 470, 250, 100, "响应（结果）", "mode/status/answer\nclaims/citations/note", "done", title_size=19, body_size=13)
    box(d, 344, 640, 320, 92, "Trace / Verify（J）", "trace：claim → chunk → parse → sha\nverify：重算哈希 + 重读原文", "done", title_size=18, body_size=13, tag="文献已实现")
    box(d, 714, 640, 330, 92, "状态机", "created → routing → retrieving\n→ evidence_ready → answered/abstain\n→ persisted → verified", "part", title_size=17, body_size=12, tag="部分")

    arrow(d, [(294, 196), (344, 196)], color="#3B73C4")
    arrow(d, [(664, 196), (714, 196)], color="#4B5563")
    arrow(d, [(1044, 180), (1100, 160)], color="#2E8B57")
    arrow(d, [(1044, 220), (1100, 280)], color="#9CA3AF", dashed=True)
    arrow(d, [(1400, 180), (1460, 196)], color="#4B5563")
    arrow(d, [(1400, 270), (1460, 260)], color="#9CA3AF", dashed=True)
    arrow(d, [(1620, 242), (1620, 300)], color="#4B5563")
    arrow(d, [(1620, 410), (1620, 470)], color="#4B5563")
    arrow(d, [(1100, 520), (1044, 520)], color="#4B5563", dashed=True)
    arrow(d, [(714, 530), (294, 530)], color="#4B5563")
    arrow(d, [(700, 590), (500, 640)], color="#4B5563", dashed=True)
    arrow(d, [(880, 590), (880, 640)], color="#4B5563", dashed=True)
    arrow(d, [(500, 242), (500, 330)], color="#9CA3AF", dashed=True)

    d.text((44, 770), "当前：入口 → qa.ask（文献薄运行时）→ retrieval/excerpt → 证据摘录/可选模型 → 持久化 → 响应；trace/verify 为独立函数/CLI/HTTP。", font=font(15), fill="#4B5563")
    d.text((44, 798), "目标：Session Manager 统一状态/预算；Router 按显式 mode 路由；执行器只经 Tool Dispatcher 调工具；模型网关只处理证据窗口；工具调用/检查点/记忆按需扩展。", font=font(15), fill="#4B5563")
    d.text((44, 826), "禁止：Runtime 直接读评测真值/整库；模型选证据/读未来行；工具内调用 LLM；静默回退。详见 docs/architecture/functional/03-runtime-session.md。", font=font(14), fill="#6B7280")
    img.save(OUT / "runtime.png")

# ---------------- numeric ----------------
def draw_numeric():
    W, H = 1840, 900
    img = Image.new("RGB", (W, H), "#FBFCFD"); d = ImageDraw.Draw(img)
    header(d, W, "数值分析：趋势预测与条件比较（F / G，规划）", "确定性数值链：原表 → 运行/观测库 → as-of 可见行 → 预测/比较 → 回执 → 显式评分；真值窗口与运行时隔离")
    box(d, 50, 150, 250, 100, "作者原表", "TXT / TSV / XLSX\n原值 · 物理行 · 表头", "plan", title_size=19, body_size=13, tag="规划")
    box(d, 330, 150, 300, 100, "run.ingest", "原值不可改 · 显式单位映射\n缺失不填补 · SHA/回执", "plan", title_size=19, body_size=13, tag="规划")
    box(d, 660, 150, 380, 100, "运行 / 观测库 science_*", "science_run · science_source · science_observation\nrun_id · study/DOI · 条件/器件/产物\nphysical_row · t · raw_value · value", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 660, 310, 380, 96, "run.query（as-of / delay）", "只读 t ≤ as_of - delay 的可见行\n不读未来/真值窗口", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1090, 230, 280, 96, "forecast.trend", "末值/早期均值/趋势基线\n样本不足 → abstain", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1090, 360, 280, 96, "compare.conditions", "同窗逐运行汇总 · 覆盖/网格\n不排名/不因果", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1430, 290, 350, 120, "预测/比较结果 + 回执", "as-of · delay · 窗口 · 输入哈希\n模型/版本 · 原始/裁剪值 · 状态", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1090, 540, 300, 120, "forecast.score", "显式事后；配对到实际行\n原预测 / 裁剪 / 观测分开\nMAE / 中位数 / P90 / 方向", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 660, 540, 380, 110, "truth_window（目标真值）", "只在显式评分时读取\nt > split 的实际行 · 不用于预测", "pink", title_size=18, body_size=13, tag="隔离")
    box(d, 1430, 470, 350, 110, "chart.render / 导出", "SVG/PNG + 数据/代码/参数哈希\n结果与回执分离", "plan", title_size=18, body_size=13, tag="规划")
    box(d, 1430, 630, 350, 100, "独立评测", "只读导出结果/回执 + 封存真值\n不进运行时库", "plan", title_size=18, body_size=13, tag="规划")

    arrow(d, [(300, 200), (330, 200)], color="#9CA3AF", dashed=True)
    arrow(d, [(630, 200), (660, 200)], color="#9CA3AF", dashed=True)
    arrow(d, [(850, 250), (850, 310)], color="#9CA3AF", dashed=True)
    arrow(d, [(1040, 350), (1090, 290)], color="#9CA3AF", dashed=True)
    arrow(d, [(1040, 370), (1090, 400)], color="#9CA3AF", dashed=True)
    arrow(d, [(1370, 280), (1430, 330)], color="#9CA3AF", dashed=True)
    arrow(d, [(1370, 410), (1430, 370)], color="#9CA3AF", dashed=True)
    arrow(d, [(1370, 300), (1400, 300), (1400, 590), (1370, 590)], color="#9CA3AF", dashed=True)
    arrow(d, [(1040, 590), (1090, 590)], color="#BE185D", dashed=True)
    arrow(d, [(1390, 600), (1430, 560)], color="#9CA3AF", dashed=True)
    arrow(d, [(1605, 410), (1605, 470)], color="#9CA3AF", dashed=True)
    arrow(d, [(1605, 580), (1605, 630)], color="#9CA3AF", dashed=True)
    d.text((50, 760), "隔离：as-of/delay 决定可见输入；预测函数不能读取 t > as_of - delay 的行；真值只在 forecast.score 中显式读取且不参与预测/调参。", font=font(15), fill="#4B5563")
    d.text((50, 788), "研究口径：原值不覆盖、缺失不补、单位显式、不把运行时长当失效标签；按研究/运行分组与时间切分；基线优先，复杂模型只作对照。", font=font(15), fill="#4B5563")
    d.text((50, 816), "当前本仓库尚未实现（状态：规划 规划）；旧仓库有 run_store/forecasting 研究基础，但不作为本仓库验收。详见 functional/05-numeric-analysis.md。", font=font(14), fill="#6B7280")
    img.save(OUT / "numeric.png")

# ---------------- evaluation ----------------
def draw_evaluation():
    W, H = 1760, 760
    img = Image.new("RGB", (W, H), "#FBFCFD"); d = ImageDraw.Draw(img)
    header(d, W, "独立评测与封存真值（K / L，规划）", "L 真值/标注与运行时隔离；K 只读导出结果/回执 + 封存真值，输出指标与报告；不回写运行时/真值")
    box(d, 50, 160, 420, 200, "L 封存真值与人工标注", "独立受保护目录/库（evals/sealed，不入 Git）\n问题/任务 · 期望答案要点\n必引证据（paper/page/quote 或 run/row）\n人工标注：标注者/时间/争议\n哈希固定 · 版本化 · 运行时不可读", "pink", title_size=22, body_size=14, tag="隔离")
    box(d, 560, 160, 420, 200, "K 独立评测 Runner", "读取导出的结果/回执（只读）\n读取封存真值/标注\n按冻结配置计算指标与对照\n输出报告/失败清单/样本分母\n不写运行时库、不回写真值", "plan", title_size=22, body_size=14, tag="规划")
    box(d, 1090, 130, 440, 120, "文献问答评测", "检索 hit@k / 范围覆盖\n引用支持精确率/召回率\n答案要点正确率 · 弃答正确率\ntrace 完整性 · verify 通过率", "plan", title_size=19, body_size=13, tag="规划")
    box(d, 1090, 270, 440, 120, "数值评测", "MAE/中位数/P90 · 分时段/分运行\n方向正确率 · 覆盖/弃答\n跨研究留出 · 防泄漏检查\n基线 vs 模型 · 固定随机种子", "plan", title_size=19, body_size=13, tag="规划")
    box(d, 1090, 410, 440, 110, "Agent 对照", "固定流程 vs Agent：工具序列\n证据准确性/完成率/成本/延迟\n不预设 Agent 更优", "plan", title_size=19, body_size=13, tag="规划")
    box(d, 560, 470, 420, 120, "运行时导出（只读）", "sessions/claims/citations/receipts\n数值结果/图表回执（规划）\n固定 DB/解析版本/模型参数", "part", title_size=19, body_size=13, tag="文献已实现/数值规划")
    box(d, 50, 470, 420, 120, "开发决策 / 路线调整", "依据报告决定改检索/解析/模型\n改动后需新版本评测\n不把测试反馈写回测试集", "white", title_size=19, body_size=13)
    arrow(d, [(470, 260), (560, 260)], color="#BE185D", dashed=True)
    arrow(d, [(770, 470), (770, 360)], color="#4B5563", dashed=True)
    arrow(d, [(980, 260), (1090, 200)], color="#4B5563", dashed=True)
    arrow(d, [(980, 300), (1090, 320)], color="#4B5563", dashed=True)
    arrow(d, [(980, 340), (1090, 460)], color="#4B5563", dashed=True)
    arrow(d, [(260, 470), (260, 360)], color="#4B5563", dashed=True)
    arrow(d, [(1530, 410), (1530, 530), (980, 530)], color="#9CA3AF", dashed=True)
    d.text((50, 640), "当前：只有 7 个单元测试 + 手工抽查/verify 5/5；没有冻结问题集、封存真值、正式指标或 Agent 对照。", font=font(15), fill="#4B5563")
    d.text((50, 668), "隔离原则：真值不进入运行时库/检索/模型提示；评测不读可变运行时库，只读导出结果/回执；测试集不用于调参；修改评测集需新版本。", font=font(15), fill="#4B5563")
    d.text((50, 696), "起步：20–30 条冻结文献问题（含无据/超范围）+ 人工必引证据标注 → evidence 基线 → 配 Key 对比 LLM → 数值评测。详见 functional/07-evaluation.md。", font=font(14), fill="#6B7280")
    img.save(OUT / "evaluation.png")

if __name__ == "__main__":
    draw_overall(); draw_functions(); draw_runtime(); draw_numeric(); draw_evaluation()
    print("saved:", [p.name for p in sorted(OUT.glob("*.png"))])


