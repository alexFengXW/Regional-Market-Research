"""Region dimension for the radar.

The platform covers the Middle East 12: Türkiye joined on 2026-12-25 and Cyprus left
the scope in the same revision. Egypt moved out of the Middle East scope on
2026-12-25 and is filed under 'africa' (data kept, not surfaced in the ME pages). Every resource carries a
`region` value; the other regions are deliberately declared here with no sources
yet, so expanding later is a data-fill (add URLs with region='africa') rather than
a schema change or a new code path.
"""

ME12 = ('阿联酋', '沙特阿拉伯', '阿曼', '约旦', '叙利亚', '巴林',
        '卡塔尔', '科威特', '黎巴嫩', '也门', '伊拉克', '土耳其')

# code, display name, in scope today
REGIONS = (
    ('me12', '中东 12 国', True),
    ('africa', '非洲', False),
    ('europe', '欧洲', False),
    ('apac', '亚太', False),
    ('cis', '中亚与独联体', False),
    ('americas', '美洲', False),
)

REGION_NAME = {code: name for code, name, _ in REGIONS}
ACTIVE_REGION = 'me12'

COUNTRY_REGION = {c: 'me12' for c in ME12}
COUNTRY_REGION['埃及'] = 'africa'      # moved to the Africa sheet on 2026-12-25
COUNTRY_REGION['跨区域'] = 'me12'   # aggregators that only ever serve the Middle East


def region_of(country):
    return COUNTRY_REGION.get(country, 'me12')


def placeholder_summary(counts=None):
    """Region chips for the page header: current region with a real count, others as 0."""
    counts = counts or {}
    return [{'code': code, 'name': name, 'active': active,
             'count': counts.get(code, 0)} for code, name, active in REGIONS]
