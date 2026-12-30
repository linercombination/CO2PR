# -*- coding: utf-8 -*-
from PIL import Image, ImageDraw, ImageFont
import math

W, H = 1840, 1000
img = Image.new("RGB", (W, H), "#FBFCFD")
d = ImageDraw.Draw(img)
FB = r"C:\Windows\Fonts\msyhbd.ttc"
FR = r"C:\Windows\Fonts\msyh.ttc"
def f(sz, b=False): return ImageFont.truetype(FB if b else FR, sz)
STYLES = {
    "blue":  dict(fill="#EAF2FD", line="#3B73C4", title="#1E3A8A", text="#1F3A5F"),
    "green": dict(fill="#E7F5EC", line="#2E8B57", title="#14532D", text="#1F3D2B"),
    "amber": dict(fill="#FFF6E5", line="#C98A1B", title="#7A4B00", text="#6B4A12"),
    "pink":  dict(fill="#FDF2F8", line="#BE185D", title="#831843", text="#7A1F4B"),
    "gray":  dict(fill="#F3F4F6", line="#9CA3AF", title="#4B5563", text="#6B7280"),
    "white": dict(fill="#FFFFFF", line="#374151", title="#111827", text="#374151"),
}
def wrap(text, font, maxw):
    lines, cur = [], ""
    for ch in text:
        if ch == "\n": lines.append(cur); cur = ""; continue
        if d.textlength(cur + ch, font=font) > maxw and cur: lines.append(cur); cur = ch
        else: cur += ch
    if cur: lines.append(cur)
    return lines
def box(x, y, w, h, title, body="", style="green", title_size=22, body_size=17, tag=""):
    s = STYLES[style]
    d.rounded_rectangle((x, y, x + w, y + h), radius=16, fill=s["fill"], outline=s["line"], width=3)
    pad = 18
    tf = f(title_size, True)
    maxw = w - 2 * pad
    if tag:
        tgf = f(14, True); tgw = d.textlength(tag, font=tgf) + 16
        d.rounded_rectangle((x + w - pad - tgw, y + 11, x + w - pad, y + 33), radius=7, fill=s["line"])
        d.text((x + w - pad - tgw + 8, y + 13), tag, font=tgf, fill="white")
        maxw = w - 2 * pad - tgw - 8
    ty = y + 11
    for ln in wrap(title, tf, maxw)[:2]:
        d.text((x + pad, ty), ln, font=tf, fill=s["title"]); ty += title_size + 7
    by = ty + 3
    bf = f(body_size)
    for ln in wrap(body, bf, w - 2 * pad):
        if by + body_size > y + h - 6: break
        d.text((x + pad, by), ln, font=bf, fill=s["text"]); by += body_size + 8
def arrow(pts, color="#4B5563", width=4, head=13, dashed=False, label=None, lpos=None, lsize=14):
    for a, b in zip(pts[:-1], pts[1:]):
        if dashed:
            seg = math.hypot(b[0]-a[0], b[1]-a[1]); n = max(1, int(seg // 13))
            for i in range(0, n, 2):
                t0=i/n; t1=min(1,(i+1)/n)
                d.line([(a[0]+(b[0]-a[0])*t0, a[1]+(b[1]-a[1])*t0), (a[0]+(b[0]-a[0])*t1, a[1]+(b[1]-a[1])*t1)], fill=color, width=width)
        else:
            d.line([a, b], fill=color, width=width)
    (x1,y1),(x2,y2)=pts[-2],pts[-1]
    ang=math.atan2(y2-y1,x2-x1)
    d.polygon([(x2,y2),(x2-head*math.cos(ang-0.42), y2-head*math.sin(ang-0.42)),(x2-head*math.cos(ang+0.42), y2-head*math.sin(ang+0.42))], fill=color)
    if label:
        lf=f(lsize); lx,ly=lpos or ((x1+x2)/2, (y1+y2)/2-22)
        tw=d.textlength(label,font=lf)
        d.rectangle((lx-4,ly-2,lx+tw+4,ly+lsize+4), fill="#FBFCFD")
        d.text((lx,ly),label,font=lf,fill="#374151")

# header
d.text((60, 30), "CO2PR Notebook — 架构（MVP v0.1）", font=f(40, True), fill="#111827")
d.text((60, 88), "本地文献证据问答（类 NotebookLM）· 原件只读 + SHA-256 追溯 · 默认离线证据摘录，可选 DeepSeek 归纳 · 2026-12-31", font=f(18), fill="#6B7280")
d.line([(60, 126), (1780, 126)], fill="#E5E7EB", width=2)

# Row 1
box(60, 150, 360, 165, "输入（只读 / 上传）", "Zotero metadata（immutable 只读）\n原始 PDF（Zotero 存储路径，不复制）\n上传 PDF（复制到 data/sources，按 SHA 命名）\n项目台账：mapping / screening / results", "blue", title_size=21, body_size=16)
box(520, 150, 430, 165, "导入与解析（版本化）", "import-zotero：SHA-256 与 results.jsonl 核对\nPoppler 读取顺序 → 清理连字 / 断行连字符\nparse_version · pages · chunks（跳过参考文献）\n低文本页 → partial；无 OCR；失败可重试", "green", title_size=21, body_size=16)
box(1050, 150, 380, 165, "SQLite 项目库（一个库）", "sources / artifacts / receipts\nparse_versions / pages / chunks\nchunks_fts（FTS5, porter）\nsessions / claims / citations / retrieval_log", "amber", title_size=21, body_size=16)
box(1530, 150, 250, 165, "原件核验", "verify：重算 SHA-256\n重读 pages + 重抽取\n核对 quote / 页 / parse", "pink", title_size=21, body_size=16)

arrow([(420, 232), (520, 232)], color="#3B73C4")
arrow([(950, 232), (1050, 232)], color="#2E8B57", label="版本化派生", lpos=(955, 198), lsize=13)
arrow([(1430, 232), (1530, 232)], color="#BE185D", dashed=True, label="trace/verify", lpos=(1440, 198), lsize=13)

# Row 2
box(60, 400, 360, 160, "① 范围与查询", "scope：all / core / topic / method / bg\n单篇范围：source:<record_id>\n中英领域别名 + 缩写/同义词\nFTS5 OR 查询；零命中 → 证据不足", "blue", title_size=21, body_size=15)
box(520, 400, 430, 160, "② 召回与重排（确定性）", "BM25 top-160 候选\n重排：术语覆盖 + 标题命中 + 数值/时长阈值\n去重 · 每篇 ≤3 · 最多 8 条\n范围与检索词写入回执", "green", title_size=21, body_size=16)
box(1050, 400, 380, 160, "③ 证据窗口", "原文精确子串（约 420 字符，对齐句界）\n页码 · chunk_uid · sha256 · score\nsource / title / DOI / 匹配术语", "amber", title_size=21, body_size=16)
box(1530, 400, 250, 160, "④ 回答", "默认：证据摘录（离线）\n可选：DeepSeek 归纳\nclaims 绑定 evidence_id\n失败/未配置 → 回退并注明", "pink", title_size=21, body_size=16)

arrow([(420, 480), (520, 480)], color="#3B73C4")
arrow([(950, 480), (1050, 480)], color="#2E8B57")
arrow([(1430, 480), (1530, 480)], color="#BE185D")
arrow([(1240, 315), (1240, 400)], color="#C98A1B", label="FTS5 / chunks", lpos=(1250, 345), lsize=13)

# Bottom
box(60, 650, 950, 150, "入口", "CLI：init / import-zotero / add / status / list / ask / trace / verify / serve\nWeb 工作台：文献库筛选 · 单篇详情 · 范围选择 · 提问 · 引用卡片 · 打开原文页\n查看出处链（trace）· 核验引用（verify：哈希 + 重抽页）· 上传 PDF", "white", title_size=21, body_size=16)
box(1060, 650, 720, 150, "出处链（可回查）", "claim → citation → chunk_uid → parse_id → parse_version\n→ artifact.sha256 → storage_uri（Zotero 路径 / 上传副本）\n→ source：record_id · Zotero item key · DOI", "pink", title_size=21, body_size=16)
arrow([(1010, 720), (1060, 720)], color="#BE185D", dashed=True)
arrow([(1420, 560), (1420, 650)], color="#BE185D")
arrow([(300, 560), (300, 650)], color="#4B5563", dashed=True, label="CLI / Web 调用", lpos=(315, 595), lsize=13)

# Notes
d.text((60, 840), "边界：① 仅正文 PDF（不含 SI / 源表 / 图内曲线）；② 页级引用，无 bbox / 表格单元 / 图注锚点；③ 低文本页已标记未 OCR；④ 无向量检索；", font=f(15), fill="#4B5563")
d.text((60, 866), "⑤ 无数值预测/趋势/比较工具与封存真值评测；⑥ 单用户本地原型，上传仅 PDF。这些属于 roadmap，不是已实现能力。", font=f(15), fill="#4B5563")
d.text((60, 900), "数据：146 篇 Zotero 已核验文献 · 3,035 页 · 13,398 检索块 · 135 完整解析 + 11 含低文本页 · 原件 594.6 MB（不入 Git）", font=f(15), fill="#6B7280")
d.text((60, 932), "图源：docs/architecture/functional/02-literature-evidence.md；代码：co2pr_nb/。", font=f(14), fill="#87938b")

img.save(r"E:\CO2PR-Notebook\docs\architecture\diagrams\literature-evidence.png")
print("saved", img.size)
