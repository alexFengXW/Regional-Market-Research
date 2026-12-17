#!/usr/bin/env python3
"""BHS 全链路 + 旅客安检检索词（英文 / 阿拉伯文），供各采集脚本共用。

德利做的是整条行李输送链：值机台 → 值机后输送轨道 → 行李运输轨道 → 分拣 →
早到区（EBS）→ 到达提取转盘，以及贯穿全线的控制与维保；同时关注机场旅客安检
（人体扫描、X 光、爆炸物探测、ETD/LEDS 等）。因此词表分两层：

1. BHS 链：强词出现即算；泛词（conveyor / carousel / belt / check-in counter）
   必须同时出现机场语境，避免矿山输送带、汽车转盘、商场柜台误报。
2. 旅客安检：具体设备名（body scanner / ETD / LEDS / security screening equipment）
   直接命中；泛词（scanner / x-ray / screening）必须叠加机场语境，并排除医疗、
   牙科、网络安全、保安服务等噪声。

匹配规则见 match()：返回命中的词列表；空列表表示无关。
"""
from __future__ import annotations

import re

# ---------------------------------------------------------------------------
# BHS 全链：强词（出现即可判定与本链相关，英文小写比较）
# ---------------------------------------------------------------------------
STRONG_EN = [
    # 总称 / 标准缩写
    "baggage", "luggage", "bhs", "hbs", "cbis", "brs", "sbd",
    "baggage system", "baggage handling", "baggage handling system",
    "baggage transport", "baggage conveyor", "baggage make-up", "baggage makeup",
    "baggage control system", "baggage management system", "bhs control",
    # 值机 / 交运
    "bag drop", "self bag drop", "self-bag drop", "baggage drop",
    "baggage acceptance", "baggage check-in", "baggage check in",
    # 分拣 / 输送
    "sortation", "sortation system", "sorter", "tilt-tray", "tilt tray",
    "tray sorter", "cross-belt", "cross belt", "vertical sorter",
    "destination coded vehicle", "dcv", "individual carrier system", "ics",
    # 早到 / 存储
    "early baggage", "early baggage storage", "ebs storage", "baggage storage",
    # 到达 / 提取
    "baggage reclaim", "baggage claim", "reclaim carousel", "arrival carousel",
    "baggage carousel", "make-up carousel", "makeup carousel", "make-up line",
    "claim belt",
    # 安检 / 追踪 / 控制
    "hold baggage screening", "baggage screening", "checked baggage inspection",
    "baggage reconciliation", "baggage tracking", "baggage tag", "bag tag",
    "sorter control", "baggage hall",
    # CPV（招标类目号）
    "34961000", "34961100", "38581000",
]

# BHS 泛词：必须叠加机场语境
WEAK_EN = [
    "conveyor", "belt conveyor", "roller conveyor", "carousel",
    "check-in counter", "check-in counters", "check in counter", "check in counters",
    "check-in desk", "check-in island", "check-in conveyor",
    "diverter", "transport conveyor", "transfer conveyor", "incline conveyor",
    "spiral conveyor", "conveyor maintenance", "sorter maintenance",
]

AIRPORT_EN = [
    "airport", "terminal", "airside", "landside", "apron", "aerodrome",
    "baggage hall", "check-in hall", "departure", "arrival", "concourse",
    "gate", "runway", "civil aviation", "icao", "iata",
]

# ---------------------------------------------------------------------------
# 旅客安检：具体设备名（强）与泛词（弱）
# ---------------------------------------------------------------------------
PAX_STRONG = [
    "security screening equipment", "security screening system",
    "security screening", "passenger screening", "passenger security screening",
    "body scanner", "body scanning", "full body scanner",
    "security scanner", "security scan",
    "x-ray scanner", "x-ray machine", "x-ray system", "x-ray inspection",
    "explosive detection system", "explosive detection equipment",
    "explosives detection", "explosive trace detection", "explosive trace detector",
    "liquid explosive detection", "liquid explosive detection system",
    "leds", "metal detector", "walk-through metal detector",
    "hand-held metal detector", "millimeter wave", "millimetre wave",
    "advanced imaging technology", "computed tomography scanner",
    "ct scanner", "ct security scanner", "security detection equipment",
    "security inspection equipment", "threat detection", "contraband detection",
    "checked baggage screening", "hold baggage screening", "baggage screening",
]

PAX_WEAK = [
    "scanner", "x-ray", "xray", "screening", "eds", "etd", "security equipment",
    "security system", "security inspection", "metal detection",
    "detection equipment",
]

# ---------------------------------------------------------------------------
# 阿拉伯语
# ---------------------------------------------------------------------------
STRONG_AR = [
    "أمتعة", "حقائب", "حقيبة", "مناولة الأمتعة", "نظام الأمتعة",
    "سيور الأمتعة", "فرز الأمتعة", "فرز الحقائب", "استلام الأمتعة",
    "دوّار الأمتعة", "حزام الأمتعة", "مخزن الأمتعة المبكر",
    "تسجيل الأمتعة", "تسليم الأمتعة الذاتي", "فحص الأمتعة",
    "مطابقة الأمتعة", "تتبع الأمتعة", "منصة تسجيل الأمتعة",
    "نظام مناولة الأمتعة", "سيور ناقلة للأمتعة",
]

WEAK_AR = [
    "ناقل", "سيور ناقلة", "قشاط ناقل", "دوّار التحميل",
    "كاونتر تسجيل الوصول", "منصة تسجيل الوصول",
]

PAX_AR = [
    "ماسح ضوئي", "ماسح الجسم", "كاشف معادن", "فحص المسافرين",
    "تفتيش المسافرين", "أجهزة فحص", "أجهزة أمنية", "أنظمة أمنية",
    "فحص الأمتعة", "تفتيش الأمتعة",
]

AIRPORT_AR = [
    "مطار", "صالة", "محطة", "أرضية تسجيل الوصول", "بوابة", "مدرج",
]

# 反向词：出现这些词时，不做 BHS / 旅检判定（避免 trolley、停车楼、广告位等）
DROP_TERMS = [
    "lost baggage", "luggage tag", "baggage trolley", "trolley", "cart rental",
    "kiosk", "food truck", "flower", "flower shop", "car park", "parking",
    "advertising", "billboard", "shop rental",
    "security guard", "security guards", "security services", "security service",
    "security insurance", "security cards", "security access cards",
    "cyber security", "cybersecurity", "anti-virus", "antivirus", "server", "servers",
    "software license", "licenses", "access cards", "unodc",
    "dental", "medical", "hospital", "clinic", "health center", "healthcare",
    "medical center", "bone density", "etd substation", "etd facilities",
    "electricity transmission", "substation", "power station", "protection relay",
    "avr panel", "lighting and lv",
]

# 兼容旧脚本的扁平词表（含 QAR/CPV 类目号）
EN = sorted(set(STRONG_EN + WEAK_EN + PAX_STRONG + PAX_WEAK + [
    "34961000", "34961100", "38581000", "airport security",
]))
AR = sorted(set(STRONG_AR + WEAK_AR + PAX_AR))


def _term_in(text: str, term: str) -> bool:
    """英文短词按词边界匹配，避免 eds 命中 needs、ics 命中 statistics。"""
    if term.isascii() and len(term) <= 5 and term.isalpha():
        return re.search(r"(?<![a-z0-9])" + re.escape(term) + r"(?![a-z0-9])", text) is not None
    return term in text


def _find(text: str, terms: list[str]) -> list[str]:
    out = []
    for term in terms:
        if _term_in(text, term) and term not in out:
            out.append(term)
    return out


def _uniq(items: list[str]) -> list[str]:
    seen = set()
    out = []
    for item in items:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out


def match(title: str | None, extra: str = "", include_security: bool = True) -> list[str]:
    """返回命中的词列表；空列表表示与 BHS 链 / 旅客安检无关。

    extra 可传采购单位、分类页、国家或描述；机场语境也会从 extra 中识别。
    """
    title = title or ""
    extra = extra or ""
    text = f"{title} {extra}".lower()
    ar_text = f"{title} {extra}"

    if any(term in text for term in DROP_TERMS):
        return []

    hits = _find(text, STRONG_EN)
    if not hits:
        hits = _find(ar_text, STRONG_AR)
    if include_security:
        hits += _find(text, PAX_STRONG)
        hits += _find(ar_text, PAX_AR)

    has_airport = any(term in text for term in AIRPORT_EN) or any(
        term in ar_text for term in AIRPORT_AR
    )
    if hits:
        return _uniq(hits)
    if not has_airport:
        return []

    weak = _find(text, WEAK_EN)
    weak += _find(ar_text, WEAK_AR)
    if include_security:
        weak += _find(text, PAX_WEAK)
    return _uniq(weak)
