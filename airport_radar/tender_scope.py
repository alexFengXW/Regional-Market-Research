"""Is this tender actually about baggage handling or passenger screening?

The first tender pass used a loose "airport / terminal" keyword, so tower roof
repairs, gate-lounge glass partitions, bank branches inside a terminal and PA
systems all qualified. They are airport works, not our equipment.

Policy (2026-12-09): a tender is in scope only when the notice itself names
baggage handling equipment or passenger/checked-baggage screening equipment.
An airport building/IT/maintenance job is out of scope even when the same client
also buys BHS — "same owner" is not evidence of scope.
"""
from __future__ import annotations

import re

# Equipment / system names. Arabic and Greek included because the target
# portals publish in the local language and the English page is often missing.
STRONG = [
    ('baggage handling system', r'baggage\s+handling\s+system'),
    ('BHS', r'\bbhs\b'),
    ('HBS', r'\bhbs\b'),
    ('hold baggage screening', r'hold\s+baggage\s+screening'),
    ('CBIS', r'\bcbis\b'),
    ('checked baggage inspection', r'checked\s+baggage\s+inspection'),
    ('EDS', r'\beds\b|explosive\s+detection\s+system'),
    ('ETD', r'\betd\b|explosive\s+trace\s+detection'),
    ('LEDS', r'\bleds\b|liquid\s+explosive\s+detection'),
    ('baggage conveyor', r'baggage\s+conveyor|conveyor\s+belt|belt\s+conveyor'),
    ('baggage carousel', r'carousel|baggage\s+claim|baggage\s+reclaim|claim\s+belt'),
    ('sortation', r'sortation|sorter\b|baggage\s+sorting'),
    ('early baggage storage', r'early\s+baggage\s+(?:storage|store)|\bebs\b|tilt[\s-]?tray|tray\s+sorter|cross[\s-]?belt'),
    ('BRS / 追踪', r'baggage\s+reconciliation|\bbrs\b|baggage\s+tracking|rfid\s+baggage'),
    ('自助托运', r'self[\s-]?bag[\s-]?drop|\bbag\s+drop\b'),
    ('值机传送', r'check[\s-]?in\s+(?:conveyor|baggage|counter|desk|island)|baggage\s+conveyor|belt\s+conveyor|roller\s+conveyor'),
    ('行李再托运', r're-?check|out[\s-]?of[\s-]?gauge|make[\s-]?up\s+carousel'),
    ('行李系统', r'baggage\s+system|baggage\s+screening|baggage\s+inspection|baggage\s+handling'),
    ('旅客安检', r'passenger\s+screening|security\s+screening|security\s+checkpoint|security\s+lane'),
    ('随身行李 CT', r'\bct\b\s*(?:scanner|x-?ray)|ctix|cbis\b|carry[\s-]?on\s+(?:baggage|screening)'),
    ('X 光机', r'x-?ray\s+(?:machine|scanner|baggage|inspection)'),
    ('中文-行李', r'行李'),
    ('中文-分拣', r'分拣|输送带|传送带'),
    ('中文-值机', r'值机|托运'),
    ('中文-安检', r'安检|旅检|爆炸物探测|痕量检测|毫米波'),
    ('阿语-行李', r'الأمتعة|الحقائب|حقائب'),
    ('阿语-分拣', r'فرز\s+الأمتعة|سيور\s+الأمتعة|مناولة\s+الأمتعة'),
    ('阿语-安检', r'فحص\s+الأمتعة|تفتيش\s+الحقائب|أجهزة\s+الأشعة'),
    ('希腊语-行李', r'αποσκευ'),
    ('希腊语-分拣', r'διαλογή\s+αποσκευών'),
    ('希腊语-安检', r'έλεγχος\s+αποσκευών'),
]

# Airport works that are definitely not our equipment. Used to explain a
# rejection, never to override a STRONG hit.
NEGATIVE = [
    ('塔台/空管', r'control\s+tower|air\s+traffic|\batc\b|\bradar\b|\bils\b|\bvordme\b|塔台|空管|雷达'),
    ('跑道/机坪', r'runway|taxiway|apron\s+(?:works|rehabilitation|paving)|跑道|滑行道|机坪'),
    ('屋面/防水', r'\broof|waterproof|屋面|防水'),
    ('玻璃隔断/装修', r'glass\s+partition|fit[\s-]?out|interior\s+works|装修|隔断|吊顶'),
    ('家具/办公', r'furniture|office\s+equipment|家具|传真'),
    ('保洁/绿化', r'cleaning|housekeeping|landscap|gardening|清洁|保洁|绿化'),
    ('供电/UPS', r'\bups\b|generator|power\s+(?:upgrade|supply)|chiller|cooling\s+tower|'
                  r'hvac|substation|不间断电源|发电机组|制冷|冷却塔|电力增容'),
    ('弱电/通信', r'public\s+address|\bpa\s+system|voice\s+communication|radio\s+system|'
                  r'broadcast|telecom|\bcctv\b|access\s+control|广播|对讲|语音通信|通信系统|监控'),
    ('商铺/餐饮/银行', r'retail|concession|bank\s+(?:branch|service)|food\s+court|catering|'
                       r'lounge\s+fit|vip\s+lounge|商铺|特许经营|餐饮|银行|贵宾厅'),
    ('旅客服务', r'\bprm\b|reduced\s+mobility|wheelchair|porter|baggage\s+wrapping|'
                 r'行李搬运|轮椅|残障'),
    ('车辆/停车', r'parking|car\s+rental|shuttle\s+bus|vehicle|停车|车辆'),
    ('咨询/监理', r'consultancy|consultant|project\s+management|supervision|independent\s+engineer|'
                  r'咨询|监理|项目管理|独立工程师'),
    ('机场总体', r'master\s+plan|总体规划|扩建工程$'),
]

# Manpower / concession services that mention baggage but buy no equipment.
VETO = [
    ('行李搬运特许', r'porter|baggage\s+wrapping|行李搬运|搬运服务|نقل\s+أمتعة'),
]
VETO_RE = [(label, re.compile(pat, re.I)) for label, pat in VETO]
STRONG_RE = [(label, re.compile(pat, re.I)) for label, pat in STRONG]
NEG_RE = [(label, re.compile(pat, re.I)) for label, pat in NEGATIVE]

# Discovery vocabulary: what to search on portals and in engines. Every phrase
# names equipment, never "airport" alone.
TENDER_QUERIES = [
    'baggage handling system tender airport',
    'BHS replacement tender airport',
    'hold baggage screening HBS tender',
    'checked baggage EDS CT scanner tender airport',
    'baggage conveyor carousel supply installation tender',
    'baggage sortation system tender airport',
    'self bag drop tender airport',
    'passenger security screening lane tender airport',
    'مناقصة مناولة الأمتعة مطار',
    'مناقصة فحص الأمتعة مطار',
    'مناقصة سيور الأمتعة',
    'διαγωνισμός σύστημα διαχείρισης αποσκευών',
]


def classify(*texts: str) -> dict:
    """Return {'grade','strong','negative','reason'} for a notice title/body."""
    blob = ' '.join(t for t in texts if t)
    veto = [label for label, rx in VETO_RE if rx.search(blob)]
    if veto:
        return {'grade': 'off_topic', 'strong': [], 'negative': veto,
                'reason': '人工搬运/服务特许，不含行李系统设备：' + '、'.join(veto)}
    strong = [label for label, rx in STRONG_RE if rx.search(blob)]
    neg = [label for label, rx in NEG_RE if rx.search(blob)]
    if strong:
        return {'grade': 'explicit', 'strong': strong, 'negative': neg,
                'reason': '公告出现设备范围：' + '、'.join(strong[:4])}
    if neg:
        return {'grade': 'off_topic', 'strong': [], 'negative': neg,
                'reason': '机场工程但非行李/安检设备：' + '、'.join(neg[:3])}
    return {'grade': 'off_topic', 'strong': [], 'negative': [],
            'reason': '公告未出现行李处理或旅客/行李安检设备范围'}


if __name__ == '__main__':
    import sys
    for line in sys.argv[1:]:
        print(classify(line))
