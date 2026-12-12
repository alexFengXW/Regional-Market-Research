import json, os

BASE = r'C:/Users/Alexf/.wpscomate/agent/projects/bhs-radar/airport_radar'
TODAY = '2026-12-12'

# ---------- 1. 视频：只保留能看出机场旅检/安检设备项目的条目 ----------
src = json.load(open(os.path.join(BASE, 'videos-2026-12-12.json'), encoding='utf-8'))
keep_urls = {
    # 设备/项目类：ARS 设备演示、机场安检通道投运、CT/X 光部署
    'https://www.youtube.com/watch?v=G8fdqebln7s',  # ATRS 自动回框系统
    'https://www.youtube.com/watch?v=Dq8f6lS3p1w',  # 待定（占位，不存在则跳过）
}
# 按标题匹配，避免依赖具体 ID
keep_titles = [
    'ATRS - Automatic Tray Return Systems',
    'Paphos Airport: Check-In & Security Walkthrough',
    'New security checkpoint opens at Denver',
    "Introducing DEN's new East Security Checkpoint",
    'Austin airport installing X-Ray scanners',
]
notes = {
    'ATRS - Automatic Tray Return Systems': '设备厂商（CITCOnveyors）发布的自动回框系统（ATRS）实拍：机场安检通道内空托盘回流与分发，含通道端部托盘堆叠演示；属于我方安检通道内回框设备范围。',
    'Paphos Airport: Check-In & Security Walkthrough': '塞浦路斯帕福斯机场（LCPH）值机与安检流程实拍，画面可见值机岛、随身行李安检通道与托盘；仅作现场状况参考，未披露设备品牌与改造计划。',
    'New security checkpoint opens at Denver': '美国丹佛国际机场新安检通道启用的电视新闻报道，画面为新建安检大厅与通道设备；非中东项目，作为安检通道建设形态参考。',
    "Introducing DEN's new East Security Checkpoint": '丹佛机场官方账号发布东侧新安检通道介绍，画面为通道布局、托盘输送与检查设备；非中东项目，作通道设计参考。',
    'Austin airport installing X-Ray scanners': 'KXAN 报道奥斯汀机场在 TSA 安检通道安装 X 光机，画面含设备到场与安装；非中东项目，作设备更新参考。',
}
items = []
for v in src['items']:
    for kt in keep_titles:
        if v['title'].startswith(kt):
            v = dict(v)
            v['note'] = notes.get(kt, v.get('note', ''))
            items.append(v)
            break
src['items'] = items
src['new'] = len(items)
json.dump(src, open(os.path.join(BASE, 'videos-2026-12-12.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('videos kept:', len(items))
for v in items:
    print(' -', v['country'], v['title'][:60])

# ---------- 2. 今日线索 ----------
cur = {'date': TODAY, 'items': [
 dict(
   kind='lead_opportunity', item_key='sa-jed-t4-phased-operations-2026-09',
   country='沙特阿拉伯', track='bhs', subtype='航站楼复投运 / 系统范围未披露',
   title='吉达阿卜杜勒阿齐兹国王机场 T4（原南航站楼改造）9 月 27 日分期投运：新增 1500 万人次，行李系统范围未披露',
   status='monitor',
   source_url='https://www.arabnews.com/tourism-transport/jeddah-airports-terminal-4-begins-phased-operations-adding-15m-passenger-capacity-3003380',
   published_at='2026-09-27',
   details=dict(
     note='Arab News 2026-09-27 报道：吉达机场 T4（由 1981 年启用的南航站楼改造）自 9 月 27 日起分期投运，先迁移 Wizz Air、AJet、SalamAir 航班，随后按计划迁入其他外国航司。T4 建筑面积 9.7 万平方米、年能力 1500 万人次，设有朝觐与副朝团队值机专用设施。报道只写“先进运营系统”，未披露行李处理系统、值机托运或旅检设备的供货商与改造范围。',
     buyer='Jeddah Airports Company（JEDCO）',
     owner='沙特民航总局（GACA）',
     scope_grade='monitor：航站楼复投运，BHS 与旅检范围未披露',
     access_note='公开报道可读；设备包件需向 JEDCO 采购部门求证',
     follow_up_action='向 JEDCO 询问 T4 行李系统是否沿用原南航站楼设备、后续 T2 新建（2026 开工）招标计划',
     evidence_urls=['https://www.arabnews.com/tourism-transport/jeddah-airports-terminal-4-begins-phased-operations-adding-15m-passenger-capacity-3003380'],
     cross_border=False)),
 dict(
   kind='lead_opportunity', item_key='ae-shj-24bn-expansion-2027-2026-11',
   country='阿联酋', track='bhs', subtype='机场扩建 / BHS 范围待核',
   title='沙迦机场 24 亿迪拉姆扩建：2027 年底容量提至 2500 万人次，行李系统改造范围未披露',
   status='monitor',
   source_url='https://gulfnews.com/business/aviation/sharjah-airport-targets-25-million-passengers-by-2027-with-dh24-billion-expansion-1.500732799',
   published_at='2026-11-02',
   details=dict(
     note='Gulf News 2026-11-02：沙迦机场管理局（SAA）推进 24 亿迪拉姆扩建与基建包，目标 2027 年底年容量超 2500 万人次；2026 年前三季度客流 1160 万人次，2025 年约 1948 万人次（+13.9%），航线超 100 个目的地。报道未列行李处理或安检设备包件。库内 2025 年记录显示该扩建含行李系统升级（进度 71%），但本报道未再提，范围仍待核实。',
     buyer='Sharjah Airport Authority（SAA）',
     owner='沙迦政府',
     scope_grade='monitor：扩建确认，BHS/旅检包件未披露',
     access_note='公开报道可读；招标信息需查 SAA 采购与迪拜/沙迦政府采购平台',
     follow_up_action='跟踪 SAA 采购公告中的行李系统与安检设备包，核对与 Parsons 总控的扩建分期对应关系',
     evidence_urls=['https://gulfnews.com/business/aviation/sharjah-airport-targets-25-million-passengers-by-2027-with-dh24-billion-expansion-1.500732799'],
     cross_border=False)),
 dict(
   kind='lead_opportunity', item_key='qa-hia-concourse-de-opened-2025-03',
   country='卡塔尔', track='bhs', subtype='扩建完工 / 行李系统扩容已落地',
   title='哈马德机场 D、E 廊道启用完成 2018 年扩建：容量升至 6500 万人次，行李侧扩容在 RTBF 与中转区',
   status='monitor',
   source_url='https://www.gco.gov.qa/en/media-centre/top-news/hamad-international-airport-completes-expansion-project/',
   published_at='2025-03-20',
   details=dict(
     note='卡塔尔政府新闻办 2025-03-20：哈马德国际机场 D、E 廊道启用，2018 年启动的扩建完成，年容量提升至 6500 万人次以上，航站楼面积增 14% 至 84.5 万平方米，新增 17 个登机口（共 62 个）。报道未提行李系统；同期行李侧扩容见 BEUMER 远程中转行李设施（RTBF，2019-2020 授标，托盘 ICS + ECAC 标准 3 托运行李安检）。本条作为容量与廊道事实记录，BHS 扩容证据另挂 RTBF 条。',
     buyer='MATAR（卡塔尔机场运营与管理公司）',
     owner='卡塔尔民航局',
     scope_grade='explicit（容量/廊道事实）；BHS 范围见 RTBF 条',
     access_note='官方通稿可读',
     follow_up_action='关注 D、E 廊道投用后中转行李量与 RTBF 扩容需求，以及 MATAR 后续 BHS 棕地改造招标',
     evidence_urls=['https://www.gco.gov.qa/en/media-centre/top-news/hamad-international-airport-completes-expansion-project/',
                    'https://www.beumergroup.com/hamad/'],
     cross_border=False)),
]}
json.dump(cur, open(os.path.join(BASE, 'curated-2026-12-12.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('curated items:', len(cur['items']))
