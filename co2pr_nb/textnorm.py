"""Bilingual query expansion, stopwords, and evidence excerpt selection."""
from __future__ import annotations

import re
import unicodedata

# Chinese term -> English search tokens. Extend this small domain glossary as needed.
ALIASES_ZH: dict[str, tuple[str, ...]] = {
    "二氧化碳还原": ("co2", "reduction", "electrolysis", "co2rr"),
    "二氧化碳电还原": ("co2", "electrolysis", "co2rr"),
    "电还原": ("electrolysis", "reduction"),
    "电解": ("electrolysis", "electrolyzer", "electrolysis"),
    "稳定性": ("stability", "durability", "degradation"),
    "稳定": ("stability", "durable"),
    "耐久": ("durability", "long", "term"),
    "寿命": ("lifetime", "durability", "longevity"),
    "长期": ("long", "term", "durable"),
    "退化": ("degradation", "degrade", "deterioration"),
    "衰减": ("degradation", "decay", "loss"),
    "失稳": ("instability", "degradation", "failure"),
    "失效": ("failure", "degradation"),
    "法拉第效率": ("faradaic", "efficiency"),
    "选择性": ("selectivity", "selective"),
    "电流密度": ("current", "density"),
    "电流": ("current",),
    "电压": ("voltage", "cell"),
    "槽压": ("cell", "voltage"),
    "电位": ("potential",),
    "阻抗": ("impedance", "eis"),
    "电化学阻抗": ("impedance", "eis"),
    "弛豫": ("relaxation", "drt"),
    "早期预警": ("early", "warning", "degradation"),
    "预警": ("warning", "early"),
    "预测": ("prediction", "predict", "forecast", "forecasting"),
    "监测": ("monitoring", "monitor"),
    "膜": ("membrane",),
    "电极": ("electrode",),
    "阴极": ("cathode",),
    "阳极": ("anode",),
    "催化剂": ("catalyst", "catalytic"),
    "盐析": ("salt", "precipitation"),
    "盐沉淀": ("salt", "precipitation"),
    "洪泛": ("flooding", "flood"),
    "水淹": ("flooding", "flood"),
    "碳酸盐": ("carbonate", "carbonates"),
    "电解液": ("electrolyte",),
    "温度": ("temperature",),
    "压力": ("pressure",),
    "流量": ("flow", "rate"),
    "气体扩散电极": ("gas", "diffusion", "electrode", "gde"),
    "膜电极": ("membrane", "electrode", "assembly", "mea"),
    "流动池": ("flow", "cell"),
    "一氧化碳": ("co", "carbon", "monoxide"),
    "甲酸": ("formate", "formic", "acid"),
    "甲酸盐": ("formate",),
    "乙烯": ("ethylene", "c2h4"),
    "甲烷": ("methane", "ch4"),
    "制氢": ("hydrogen", "evolution", "her"),
    "析氢": ("hydrogen", "evolution", "her"),
    "运行": ("operation", "operando", "electrolysis"),
    "实验": ("experiment", "experimental"),
    "数据": ("data",),
    "条件": ("condition", "conditions"),
    "比较": ("compare", "comparison"),
    "影响": ("effect", "influence", "impact"),
    "因素": ("factor", "factors"),
    "机制": ("mechanism", "mechanistic"),
    "原因": ("cause", "origin", "mechanism"),
    "如何": ("how",),
    "为什么": ("why",),
    "多久": ("long", "hour", "lifetime"),
    "小时": ("hour", "h"),
    "文献": ("paper", "study", "report"),
    "研究": ("study", "research"),
    "作者": ("author", "authors"),
    "方法": ("method", "methodology"),
    "证据": ("evidence",),
    "综述": ("review",),
    "催化剂层": ("catalyst", "layer"),
    "离子交换膜": ("ion", "exchange", "membrane"),
    "阴离子交换膜": ("anion", "exchange", "membrane", "aem"),
    "阳离子交换膜": ("cation", "exchange", "membrane", "cem"),
    "双极膜": ("bipolar", "membrane", "bpm"),
    "压力降": ("pressure", "drop"),
    "压差": ("pressure", "difference", "drop"),
}

# Acronyms and common English synonyms -> extra search tokens.
EN_SYNONYMS: dict[str, tuple[str, ...]] = {
    "fe": ("faradaic", "efficiency"),
    "eis": ("impedance",),
    "drt": ("relaxation", "distribution"),
    "co2rr": ("co2", "reduction", "electrolysis"),
    "co2r": ("co2", "reduction"),
    "co2": ("co2",),
    "gde": ("gas", "diffusion", "electrode"),
    "mea": ("membrane", "electrode", "assembly"),
    "aem": ("anion", "exchange", "membrane"),
    "cem": ("cation", "exchange", "membrane"),
    "bpm": ("bipolar", "membrane"),
    "rul": ("remaining", "useful", "life"),
    "her": ("hydrogen", "evolution"),
    "oer": ("oxygen", "evolution"),
    "stability": ("durability", "degradation"),
    "durability": ("stability", "degradation"),
    "degradation": ("stability", "durability", "failure"),
    "lifetime": ("durability", "longevity"),
    "selectivity": ("selective", "faradaic"),
    "flooding": ("flood", "water"),
    "precipitation": ("salt",),
    "impedance": ("eis",),
    "voltage": ("cell", "potential"),
    "forecast": ("prediction", "predict"),
    "forecasting": ("prediction", "predict"),
    "prediction": ("predict", "forecast"),
}

STOPWORDS = set(
    """a an the and or but if then than so of to in on at by for with from into over under
    is are was were be been being am do does did done doing have has had having
    can could should would may might must will shall this that these those there here
    it its they them their we us our you your i me my he she his her
    what which who whom whose when where why how
    about as not no nor only just also more most some such any all both each other
    show shows report reports reported tell give find list summarise summarize please
    paper papers study studies article articles literature evidence based according
    between within during before after while using used use uses main mainly
    possible whether much many long often
    influence influences influenced affect affects affecting factor factors impact impacts
    cause causes lead leads contribute contributes determine determines relationship relate related
    describe describes explain explains discuss discusses
    """.split()
)
STOPWORDS.discard("co")
STOPWORDS.discard("fe")

_TOKEN_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+./-]*")
_WORD_RE = re.compile(r"[A-Za-z0-9]+")


def normalize(text: str) -> str:
    return unicodedata.normalize("NFKC", text).lower()


def _clean_token(token: str) -> str:
    token = token.lower().strip(".-/")
    parts = [p for p in re.split(r"[^a-z0-9]+", token) if p]
    return parts[0] if parts else ""


def expand_query(question: str) -> list[str]:
    """Return ordered, de-duplicated English search tokens for an English/Chinese question."""
    raw = unicodedata.normalize("NFKC", question)
    low = raw.lower()
    terms: list[str] = []
    seen: set[str] = set()

    def add(token: str) -> None:
        token = _clean_token(token)
        if not token or token in STOPWORDS or token in seen:
            return
        if len(token) < 2 and not token.isdigit():
            return
        seen.add(token)
        terms.append(token)

    def expand_synonyms(token: str) -> None:
        for extra in EN_SYNONYMS.get(token, ()):
            add(extra)

    # ASCII tokens from the original question (works for English and mixed questions).
    for match in _TOKEN_RE.finditer(raw):
        token = _clean_token(match.group(0))
        if not token:
            continue
        before = len(terms)
        add(token)
        if len(terms) > before:
            expand_synonyms(token)

    # Chinese glossary (longest keys first so multi-character terms win).
    for zh in sorted(ALIASES_ZH, key=len, reverse=True):
        if zh in low:
            for en in ALIASES_ZH[zh]:
                add(en)

    # A query made only of Chinese text can still hit English papers via the glossary.
    return terms[:32]


def build_fts_query(terms: list[str]) -> str:
    """Build an OR query for FTS5; all terms are simple tokens."""
    safe = []
    for t in terms:
        t = _WORD_RE.sub("", t) or _clean_token(t)
        if t:
            safe.append('"' + t.replace('"', '""') + '"')
    return " OR ".join(dict.fromkeys(safe))


def _stem(term: str) -> str:
    for suffix in ("ations", "ation", "ities", "ments", "ment", "ings", "ing", "ers", "ity", "ed", "es", "s"):
        if len(term) > len(suffix) + 3 and term.endswith(suffix):
            return term[: -len(suffix)]
    return term


def _find_occurrences(low_text: str, terms: list[str]) -> list[tuple[int, int, str]]:
    hits: list[tuple[int, int, str]] = []
    for term in terms:
        stem = _stem(term)
        variants = [term]
        if stem and stem != term:
            variants.append(stem)
        found = False
        for variant in variants:
            for m in re.finditer(r"(?<![a-z0-9])" + re.escape(variant), low_text):
                hits.append((m.start(), m.end(), term))
                found = True
        if not found:
            continue
    hits.sort(key=lambda x: x[0])
    return hits


def best_excerpt(text: str, terms: list[str], target: int = 420) -> tuple[int, int, str]:
    """Pick an exact substring window around the best query-term match."""
    low = normalize(text)
    hits = _find_occurrences(low, terms)
    if not hits:
        end = min(len(text), target)
        quote = text[:end].strip()
        start = text.find(quote) if quote else 0
        return max(0, start), max(0, start) + len(quote), quote

    best = None
    for pos, _, _ in hits[:60]:
        start = max(0, pos - 140)
        end = min(len(text), pos + target)
        # Prefer the nearest preceding sentence/paragraph boundary, else a word boundary.
        left = -1
        for marker in (". ", ".\n", "\n\n", "\n"):
            idx = text.rfind(marker, max(0, pos - 340), pos)
            if idx > left:
                left = idx
        if left != -1:
            start = left + (2 if text[left:left+2] == ". " else 1)
        else:
            sp = text.rfind(" ", max(0, pos - 80), pos)
            if sp != -1:
                start = sp + 1
        # Extend to the end of the current sentence, within the target window.
        right = -1
        for marker in (". ", ".\n", "?\n", "!\n", "\n\n"):
            idx = text.find(marker, pos + 40, min(len(text), end + 220))
            if idx != -1 and (right == -1 or idx < right):
                right = idx
        if right != -1:
            end = min(len(text), right + (2 if text[right:right+2] == ". " else 1))
        else:
            sp = text.find(" ", end, min(len(text), end + 90))
            if sp != -1:
                end = sp
        piece = text[start:end]
        lead = len(piece) - len(piece.lstrip())
        s = start + lead
        e = end
        while e > s and text[e - 1].isspace():
            e -= 1
        quote = text[s:e]
        if not quote:
            continue
        covered = {t for _, _, t in _find_occurrences(low[s:e], terms)}
        duration_bonus = 0
        if any(t.isdigit() for t in terms) and any(t.startswith("hour") or t in ("h", "min", "minutes", "day", "days") for t in terms):
            if re.search(r"\d+(?:\.\d+)?\s*[+–-]?\s*(?:hours?|h)\b", low[s:e]):
                duration_bonus = 2
        score = (len(covered) + duration_bonus, -abs((s + e) / 2 - pos), -abs((e - s) - 360) / 100.0)
        if best is None or score > best[0]:
            best = (score, s, e)
    if best is None:
        quote = text[:target].strip()
        s = text.find(quote) if quote else 0
        return max(0, s), max(0, s) + len(quote), quote
    _, s, e = best
    return s, e, text[s:e]


def count_matched_terms(text: str, terms: list[str]) -> list[str]:
    low = normalize(text)
    found = []
    for t in terms:
        stem = _stem(t)
        if re.search(r"(?<![a-z0-9])" + re.escape(stem or t), low):
            found.append(t)
    return found
