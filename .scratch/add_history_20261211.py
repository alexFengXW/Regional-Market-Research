import json, sqlite3, datetime

DB = r'C:/Users/Alexf/.wpscomate/agent/projects/bhs-radar/airport_radar/radar.sqlite3'
TODAY = '2026-12-11'
NOW = '2026-12-11T18:00:00+08:00'

items = [
    dict(
        item_key='salalah-bhs-2015',
        country='阿曼',
        subtype='新建航站楼 · 整包 BHS',
        title='塞拉莱新航站楼 BHS · Vanderlande',
        status='delivered',
        source_url='https://www.vanderlande.com/references/oman-airports/',
        published_at='2015-11-01',
        details=dict(
            airport='Salalah International Airport (OOMS)',
            owner='Oman Airports',
            supplier='Vanderlande',
            main_contractor='',
            components='新航站楼整包 BHS；设计容量 200 万人次/年、可扩至 600 万；到达/离港输送与分拣',
            amount='',
            amount_scope='BHS 合同金额未公开',
            spares_supplier='',
            year_note='2012 年开工，2015-11 随新航站楼投运',
            note='厂商案例披露：该系统为阿曼首套自动化 BHS，投运后与马斯喀特一并由 Vanderlande 提供运维；2023 年厂商引用业主数据称可用率 99.99%、无遗失行李。2022 年 Oman Airports 与 Vanderlande 续签六年运维，范围扩至杜库姆机场。',
            evidence_urls=['https://www.vanderlande.com/references/oman-airports/'],
        ),
    ),
    dict(
        item_key='dxb-t3-bhs-2008',
        country='阿联酋',
        subtype='航站楼 BHS · 托盘输送',
        title='迪拜 T3 行李系统 · Siemens 集成',
        status='delivered',
        source_url='https://www.nexans.com.au/en/Market-Solutions-and-Services/Utility---Power-Distributions/Transmission-and-Distribution/Dubai-Airport-T3-C3-extension.html',
        published_at='2008-10-14',
        details=dict(
            airport='Dubai International Airport, Terminal 3 (OMDB)',
            owner='Dubai Airports',
            supplier='Siemens（机电与系统集成，BHS 分包未公开）',
            main_contractor='',
            components='托盘式高速输送与分拣；21 个安检注入点、49 条 make-up 分拣道、4,500 个早到行李存储位；行李系统约 90 km 输送线',
            amount='',
            amount_scope='T3 总造价约 45 亿美元，BHS 包金额未公开',
            spares_supplier='',
            year_note='T3 于 2008-10-14 投运，分四阶段开通以缓解 BHS 与 IT 压力',
            note='Nexans 案例把 T3 列为西门子中东项目，并为该 BHS 供应 200 km 电力与控制电缆，可证 Siemens 深度参与；但 BHS 具体分包与合同额无公开文件，厂商栏按“集成方”记录。系统规模数据取自公开资料，未获业主逐项确认。',
            evidence_urls=[
                'https://www.nexans.com.au/en/Market-Solutions-and-Services/Utility---Power-Distributions/Transmission-and-Distribution/Dubai-Airport-T3-C3-extension.html',
                'https://media.dubaiairports.ae/terminal-3/',
            ],
        ),
    ),
    dict(
        item_key='auh-siemens-2015',
        country='阿联酋',
        subtype='既有航站楼 BHS 扩容',
        title='阿布扎比 T1/T3 行李系统扩容 · Siemens',
        status='delivered',
        source_url='https://www.wam.ae/en/details/1395288266591',
        published_at='2015-11-21',
        details=dict(
            airport='Abu Dhabi International Airport, T1 / T3 (OMAA)',
            owner='Abu Dhabi Airports',
            supplier='Siemens',
            main_contractor='',
            components='T1 新增行李输送线与全自动托运行李安检（HBS）+ 爆炸物痕量探测（ETD），替代原大厅人工安检；T3 值机能力翻倍并扩建分拣区',
            amount='',
            amount_scope='合同金额未公开',
            spares_supplier='',
            year_note='2015-11 宣布，计划 2016 年初完成',
            note='阿联酋通讯社（WAM）报道，项目由阿布扎比机场与 Siemens 合作交付；同一报道称 Siemens 此前已完成 T3 中转行李设施与中东首个美国预清关航站楼的 BHS。T-A 新航站楼（2023 投运）不在本条范围。',
            evidence_urls=['https://www.wam.ae/en/details/1395288266591'],
        ),
    ),
    dict(
        item_key='jeddah-t1-vanderlande-2011',
        country='沙特阿拉伯',
        subtype='新建航站楼 · 整包 BHS',
        title='吉达新 T1 行李系统 · Vanderlande',
        status='awarded',
        source_url='https://m.zhangqiaokeyan.com/academic-journal-foreign_airports-international_thesis/0204183566.html',
        published_at='2011-09-01',
        details=dict(
            airport='King Abdulaziz International Airport, New Terminal 1 (OEJN)',
            owner='GACA / Jeddah Airports',
            supplier='Vanderlande Industries',
            main_contractor='Saudi Binladin Group（航站楼总包）',
            components='新航站楼 BHS 供货与安装（分包细项未公开）',
            amount='1.25 亿欧元 / 1.674 亿美元',
            amount_scope='BHS 供货与安装合同额，按 2011 年 9 月行业期刊摘要口径',
            spares_supplier='',
            year_note='2011 年授标；航站楼原计划 2014 年开通，实际分阶段至 2019 年',
            note='《Airports International》2011 年第 9 期摘要记载：Vanderlande 赢得 1.25 亿欧元（1.674 亿美元）合同，为新航站楼供货并安装 BHS，属沙特 Binladin 集团航站楼总包的一部分。仅取得期刊索引摘要，未获原刊与合同文本，金额与范围待原刊核对。',
            evidence_urls=['https://m.zhangqiaokeyan.com/academic-journal-foreign_airports-international_thesis/0204183566.html'],
        ),
    ),
    dict(
        item_key='medina-t2-leonardo-2026',
        country='沙特阿拉伯',
        subtype='航站楼扩建 · 交叉带分拣',
        title='麦地那 T2 扩建行李系统 · Leonardo / MAFA / BELTCON',
        status='awarded',
        source_url='https://asianaviation.com/posts/leonardo-group-wins-baggage-handling-deal-in-saudi-arabia',
        published_at='2026-09-22',
        details=dict(
            airport='Prince Mohammed bin Abdulaziz International Airport, Terminal 2 (OEMA)',
            owner='Tibah Airports Operation Company',
            supplier='Leonardo（MBHS 分拣机与 SAC）；MAFA + BELTCON（系统集成与交付）',
            main_contractor='MAFA Co. Ltd. + BELTCON',
            components='MBHS 交叉带分拣机 + Sort Allocation Computer（SAC），覆盖离港、中转与到达行李',
            amount='',
            amount_scope='合同金额未公开',
            spares_supplier='',
            year_note='2026-09 授标；2027-01 进场安装，2027-04 计划调试',
            note='Leonardo 首次向沙特输出 MBHS 交叉带分拣技术；麦地那机场现约 800 万人次/年，扩建后目标 1,800 万。公开信息未披露分拣机数量、线体长度与峰值处理能力。属已授标、未投运项目。',
            evidence_urls=[
                'https://asianaviation.com/posts/leonardo-group-wins-baggage-handling-deal-in-saudi-arabia',
                'https://www.aviation-report.com/leonardo-porta-per-la-prima-volta-in-arabia-saudita-il-sistema-mbhs-cross-belt-sorter-contratto-per-laeroporto-di-medina/',
            ],
        ),
    ),
]

con = sqlite3.connect(DB)
for it in items:
    con.execute(
        """INSERT INTO curated_items
           (kind,item_key,linked_resource_id,country,track,subtype,title,status,source_url,
            published_at,observed_at,details_json,updated_at,first_seen)
           VALUES ('historical_project',?,NULL,?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(item_key) DO UPDATE SET
             country=excluded.country,subtype=excluded.subtype,title=excluded.title,
             status=excluded.status,source_url=excluded.source_url,published_at=excluded.published_at,
             observed_at=excluded.observed_at,details_json=excluded.details_json,updated_at=excluded.updated_at""",
        (it['item_key'], it['country'], 'bhs', it['subtype'], it['title'], it['status'],
         it['source_url'], it['published_at'], TODAY,
         json.dumps(it['details'], ensure_ascii=False), NOW, TODAY),
    )
con.commit()
print('inserted', con.execute("select count(*) from curated_items where kind='historical_project'").fetchone()[0])
con.close()
