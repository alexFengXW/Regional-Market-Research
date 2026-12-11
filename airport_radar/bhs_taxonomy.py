"""BHS relevance policy and multilingual search vocabulary.

An airport construction project is never promoted to BHS merely because it has a
terminal. Existing record IDs are classified once during the v2 migration.
"""

COMPONENTS = (
    '值机托运/自助托运', '行李输送', '分拣/转运', '到达提取',
    '安检/HBS/EDS', 'BRS/追踪', '控制/集成', '维保/升级',
)
SCOPES = ('explicit', 'specialized', 'monitor', 'context', 'excluded')
SECTIONS = ('lead', 'tender', 'economy', 'hidden')
STAGES = ('tracking', 'planning', 'awarded', 'closed', 'open', 'portal', 'source', 'background', 'unknown')

# A section is a reading workflow, while bhs_scope is an evidence standard.
# A procurement portal is never counted as an explicit tender notice.
def section_for(category, scope):
    if scope == 'excluded': return 'hidden'
    if category == '招标': return 'tender'
    if category in ('经济', '局势', '概况', '历史'): return 'economy'
    if category == '战略' and scope != 'explicit': return 'economy'
    if scope in ('explicit', 'specialized', 'monitor'): return 'lead'
    return 'hidden'

def stage_for(section, scope):
    if section == 'tender': return 'portal' if scope != 'explicit' else 'unknown'
    if section == 'lead': return 'source' if scope != 'explicit' else 'unknown'
    if section == 'economy': return 'background'
    return 'unknown'

KNOWN_STAGES = {17:'tracking',36:'planning',53:'awarded',84:'closed',
                153:'planning',154:'awarded',155:'awarded',156:'awarded'}

# These tokens expand on-screen search; presence in a generic portal alone is not
# evidence of a BHS project. Arabic and Greek are useful for the target markets.
SEARCH_TERMS = {
    '值机托运/自助托运': ['值机托运','自助托运','自助行李托运','自助值机','值机柜台','值机岛','值机台','值机输送','self bag drop','self-bag drop','sbd','bag drop','bag drop desk','check-in conveyor','check-in baggage','check-in counter','check-in desk','check-in island','check-in kiosk','تسليم الأمتعة الذاتي','تسجيل الأمتعة','كاونتر تسجيل الوصول','أرضية تسجيل الوصول','αυτοεξυπηρέτηση αποσκευών'],
    '行李输送': ['行李输送','行李传送带','行李传输','行李输送线','输送轨道','皮带输送机','辊道输送机','baggage handling','bhs','baggage conveyor','belt conveyor','roller conveyor','transport conveyor','transfer conveyor','inclined conveyor','diverter','conveyor belt','conveyor system','individual carrier system','ics','34961000','34961100','مناولة الأمتعة','سيور الأمتعة','نظام نقل الأمتعة','قشاط ناقل','سيور ناقلة','ناقل الأسطوانات','σύστημα διαχείρισης αποσκευών'],
    '分拣/转运': ['行李分拣','转运行李','分拣机','行李分类','分拣转盘','托盘分拣机','交叉带分拣机','早到行李存储','早到区','出发转盘','baggage sortation','sorter','tilt-tray','tray sorter','cross-belt sorter','make-up carousel','makeup carousel','transfer baggage','early baggage storage','early baggage store','ebs','فرز الأمتعة','فرز الحقائب','نظام الفرز الآلي','نقل الأمتعة','مخزن الأمتعة المبكر','دوّار التحميل','διαλογή αποσκευών'],
    '到达提取': ['行李提取','行李转盘','到达行李','到达转盘','提取转盘','baggage reclaim','baggage claim','reclaim carousel','arrival carousel','baggage carousel','carousel','claim belt','baggage belt','سير استلام الأمتعة','حزام استلام الأمتعة','دوّار الأمتعة','حزام الأمتعة','استلام الأمتعة','παραλαβή αποσκευών'],
    '安检/HBS/EDS': ['托运行李安检','行李安检','安检集成','hbs','hold baggage screening','eds','explosive detection system','etd','cbis','checked baggage inspection system','in-line baggage screening','baggage screening','ct screening','38581000','فحص الأمتعة','تفتيش الحقائب','فحص الأمتعة المحتجزة','فحص الأمتعة المسجلة','نظام فحص الأمتعة','έλεγχος αποσκευών'],
    'BRS/追踪': ['行李追踪','行李核对','旅客行李匹配','brs','baggage reconciliation','baggage tracking','rfid baggage','مطابقة الأمتعة','تتبع الأمتعة','ιχνηλάτηση αποσκευών'],
    '控制/集成': ['控制系统','plc','scada','行李系统集成','bhs controls','baggage system integration','system control','تكامل نظام الأمتعة','نظام التحكم بالأمتعة'],
    '维保/升级': ['行李系统维保','行李系统升级','传送带维保','输送线维保','bhs maintenance','baggage handling maintenance','conveyor maintenance','belt maintenance','bhs upgrade','o&m baggage','retrofit baggage','صيانة نظام الأمتعة','صيانة السيور','تحديث نظام الأمتعة'],
}
GENERAL_BHS = ['bhs','baggage handling system','行李处理系统','行李系统','نظام مناولة الأمتعة','σύστημα διαχείρισης αποσκευών']
EXCLUDE_TERMS = ['runway only','roadworks','highway','airfield rehabilitation','跑道修复','公路建设','纯停车场','纯商业租赁']

EXPLICIT = {
    17: ('到达提取',),                 # Hermes Phase 2 explicitly adds claim belts
    36: ('到达提取','安检/HBS/EDS'), # QAIA claim belts + inspection systems
    53: ('行李输送','维保/升级'),     # BAC/Vanderlande BHS O&M renewal
    84: ('行李输送','值机托运/自助托运'), # Aden historical notice
}
SPECIALIZED = {
    110: ('行李输送','分拣/转运','维保/升级'),
    111: ('行李输送','分拣/转运','控制/集成','维保/升级'),
    112: ('行李输送','分拣/转运','控制/集成','维保/升级'),
    113: ('安检/HBS/EDS',),
    147: ('行李输送','分拣/转运','到达提取'),
    148: ('行李输送','分拣/转运','到达提取','安检/HBS/EDS'),
}
MONITOR_PROJECT_IDS = {2,3,9,69,76,83,87,95,108,109}
MONITOR_OTHER_IDS = {90,91,92,93,94}
EXCLUDED = {
    82: '经济特区投资报道不涉及行李系统',
    85: '援建报道聚焦道路、跑道和航管通信，未披露BHS',
    152: '机场跑道修复文件未披露BHS范围',
}

def classify(row):
    rid = int(row['id'])
    if rid in EXCLUDED:
        return ('excluded', (), EXCLUDED[rid], 0)
    if rid in EXPLICIT:
        return ('explicit', EXPLICIT[rid], '原始来源明确提及对应行李系统范围；须另查采购窗口。', 1)
    if rid in SPECIALIZED:
        return ('specialized', SPECIALIZED[rid], '专业来源按BHS关键词监测，单条项目须核业主公告。', 1)
    if row['category'] == '招标' or rid in MONITOR_PROJECT_IDS or rid in MONITOR_OTHER_IDS:
        return ('monitor', (), '仅作为BHS关键词监测入口；当前不代表有BHS招标。', 1)
    return ('context', (), '市场背景，未披露可确认的BHS范围；默认不列入BHS线索。', 1)
