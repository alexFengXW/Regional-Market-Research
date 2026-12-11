#!/usr/bin/env python3
"""BHS 全链路检索词（英文 / 阿拉伯文），供各采集脚本共用。

德利做的是整条行李输送链：值机台 → 值机后输送轨道 → 行李运输轨道 → 分拣 →
早到区（EBS）→ 到达提取转盘，以及贯穿全线的控制与维保。因此检索不能只盯
"baggage handling system" 这种整包词，还要能抓单段设备：值机柜台、皮带/辊道
输送机、转盘、托盘/交叉带分拣机、早到库、到达转盘。

匹配规则见 match()：强词单独命中即算；泛词（conveyor / carousel / belt）必须
同时出现机场语境，避免矿山输送带、汽车转盘之类的误报。
"""
# 强词：出现即可判定与本链相关（英文，小写比较）
STRONG_EN = [
    'baggage', 'luggage', 'bhs', 'hbs', 'cbis', 'brs', 'eds', 'sbd',
    'bag drop', 'self bag drop', 'self-bag drop',
    'baggage reclaim', 'baggage claim', 'reclaim carousel', 'arrival carousel',
    'baggage carousel', 'make-up carousel', 'makeup carousel',
    'early baggage', 'ebs storage',
    'sortation', 'sorter', 'tilt-tray', 'tray sorter', 'cross-belt',
    'hold baggage screening', 'baggage screening', 'checked baggage inspection',
    'baggage reconciliation', 'baggage tracking', 'baggage system',
    'individual carrier system', 'baggage handling',
]
# 泛词：必须叠加机场语境
WEAK_EN = [
    'conveyor', 'belt conveyor', 'roller conveyor', 'carousel', 'claim belt',
    'check-in counter', 'check-in desk', 'check-in island', 'check-in conveyor',
    'diverter', 'transport conveyor', 'transfer conveyor',
]
AIRPORT_EN = ['airport', 'terminal', 'airside', 'landside', 'apron', 'aerodrome',
              'baggage hall', 'check-in hall', 'departure', 'arrival']

STRONG_AR = [
    'أمتعة', 'حقائب', 'حقيبة', 'مناولة الأمتعة', 'نظام الأمتعة', 'سيور الأمتعة',
    'فرز الأمتعة', 'فرز الحقائب', 'استلام الأمتعة', 'دوّار الأمتعة', 'حزام الأمتعة',
    'مخزن الأمتعة المبكر', 'تسجيل الأمتعة', 'تسليم الأمتعة الذاتي', 'فحص الأمتعة',
    'مطابقة الأمتعة', 'تتبع الأمتعة',
]
WEAK_AR = ['ناقل', 'سيور ناقلة', 'قشاط ناقل', 'دوّار التحميل', 'كاونتر تسجيل الوصول']
AIRPORT_AR = ['مطار', 'صالة', 'محطة', 'أرضية تسجيل الوصول']

# 兼容旧脚本的扁平英文词表（含 QAR/CPV 类目号）
EN = sorted(set(STRONG_EN + WEAK_EN + ['34961000', '34961100', '38581000',
                                        'airport security', 'security screening',
                                        'x-ray', 'xray', 'scanner', 'ct scan']))
AR = sorted(set(STRONG_AR + WEAK_AR))


def match(title, extra=''):
    """返回命中的词列表；空列表表示与 BHS 链无关。extra 可传采购单位/描述。"""
    text = f'{title or ""} {extra or ""}'.lower()
    strong = [k for k in STRONG_EN if k in text] + [k for k in STRONG_AR if k in (title or '') + (extra or '')]
    if strong:
        return strong
    has_airport = any(k in text for k in AIRPORT_EN) or any(k in (title or '') + (extra or '') for k in AIRPORT_AR)
    weak = [k for k in WEAK_EN if k in text] + [k for k in WEAK_AR if k in (title or '') + (extra or '')]
    return weak if (weak and has_airport) else []
