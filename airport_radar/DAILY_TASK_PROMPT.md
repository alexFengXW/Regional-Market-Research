# 可用于后续 GPT 定时任务的指令：12 国 BHS 资源雷达

每天北京时间 09:00 对《德利 BHS 资源雷达》执行一次核查。范围：叙利亚、黎巴嫩、塞浦路斯、伊拉克、约旦、科威特、沙特阿拉伯、巴林、卡塔尔、阿联酋、阿曼、也门及跨区域来源。取得**上一版**数据库、五个 HTML 页面和完整项目包；数据库放到项目目录，命名 `radar.sqlite3`。绝不可用 `seed.json` 或旧整理 JSON 覆盖已维护的数据库。

## 范围与搜索

只把**原始公告、业主报告或供应商一手资料明确写明行李系统范围**的项目列为 `bhs_scope: "explicit"`。涵盖值机托运/自助行李托运、输送、分拣/转运、到达提取、托运行李安检 HBS/EDS、BRS/追踪、PLC/SCADA/控制集成、维保/升级。BHS 专业网站/供应商专题列为 `specialized`；政府采购、机场或采购门户在未发现具体 BHS 公告时列为 `monitor`，只当检索入口；机场战略/经济/局势/历史资料列为 `context`。跑道、公路、停机坪、货运道路、停车场、单独商业服务和未披露 BHS 的普通航站楼土建列为 `excluded` 并归档。不能因页面出现“机场扩建”就推断包含行李处理系统。

按用途填写 `section` 与 `stage`：有具体 BHS 项目机会或专业动态的归 `lead`，明确 BHS 招标公告或采购网站归 `tender`，国别经济、政治、历史与战略资料归 `economy`；无关来源归 `hidden`。招标门户的 `stage` 为 `portal`，具体公告只有核实原站开放和截止日期后才可填 `open`；已截止用 `closed`，历史授标用 `awarded`。规划项目可填 `planning`，持续跟进填 `tracking`，不明确时用 `unknown`。经济页按 `经济`、`局势`、`战略`、`历史`、`概况` 归类，每国应有至少一个可追溯的概况入口。

按国家、机场/采购人、部件组合检索中文、英文、阿文及塞浦路斯可用希腊文词。例如 `baggage handling system / BHS / 行李处理系统 / نظام مناولة الأمتعة`；`hold baggage screening / HBS / EDS / فحص الأمتعة`；`baggage conveyor / سيور الأمتعة`；`self bag drop / SBD`；`sortation / sorter / early baggage storage`；`baggage reclaim / carousel`；`baggage reconciliation / BRS`；`PLC / SCADA / controls`；`maintenance / O&M / upgrade`。也可查 `CPV 34961000`、`34961100`、`38581000`，但编码匹配仅为候选，必须核实公告正文。通过聚合站发现的项目回溯采购人公告；当前看不到原站时，标注访问限制，保留待核查，不伪装为已确认招标。

另设 **旅检** 大类：旅客或工作人员安检通道、随身行李 X 光或 CT、安检门、痕量与液体爆炸物检测、自动托盘回流及系统集成。机场生物识别通行只单列为邻近细分，不能把身份核验闸机当成安检机或安检门。托运行李 HBS/EDS 仍属 **BHS**；海关到达行李检查须单独注明，不能自动称为旅客安检。项目规划记录业主公开采购入口、确证的总包和接洽渠道。检索已交付旅检项目的供应商公开视频（YouTube、LinkedIn 等）及机场官方成果视频，记录原视频、发布者、缩略图及能交叉核实供应商的项目证据；严格区分现场交付成果、项目访谈和通用产品演示，后两者不证明装机。过往项目追查合同金额包件口径和备件供应商，未知留空。

## 每日执行

1. 每次必须以最新数据库中所有 `is_active=1` 的资源 ID 为核查全集。先记录启用总数 N，再逐条访问每条资源并在 JSON 的 `checks` 中写入一条 `changed`、`unchanged` 或 `blocked` 结果；不得因优先级、frequency 或本轮时间安排而跳过任何启用来源。A 级优先深查，B/C 级也必须检查最新索引、公告或数据期次；优先级只决定顺序和深度，不决定是否检查。当天新增来源应核实其原始页面后再入库。无法访问、仅出现登录墙、动态列表未渲染或页面错误时记 `blocked`，保留上次成功 `checked_at`，不能写成无变化。导入前核对核查 ID 集合与本轮开始时全部启用 ID 一致；任何未尝试数量必须明确列出，不能声称完成全量核查。
2. 搜索新增的**BHS 直链**、设备采购公告和可长期检索 BHS 的权威采购入口，同时补充可靠经济、政治、历史资料，与现有 URL 去重。第三方 tender 数据库只有在页面或平台筛选器能明确选到 Middle East 地区或本项目国家时才入库；仅有 BHS 关键词、但无法筛选目标国家的页面不入库。若使用外部扫描器，命中词、文本片段或聚合站标题仅作为候选，须核采购人原公告、国家、设备范围和截止时间；`BHS` 缩写或 `Jetway` 单独出现不足以确认行李系统。新链接须写 `section`、`stage`、`bhs_scope`、`bhs_components`（若只是监测入口或国别资料可空）、`bhs_note`、摘要和证据，并在 `bhs_note` 记录该来源的地域筛选方式；不用跑道、公路及无法筛国家的泛机场建设聚合链接填充数量。
3. 对核实过的来源更新 2—3 句摘要：项目写采购人、编号、BHS 部件、当前阶段、公告/截止日期和证据；规划写报告年份及实施状态；历史授标明确“已授标/过期”。如当日确实无可确认变化，在摘要里说明本次核查结果；未能访问写 `blocked`，不能断言无更新。
4. `changed` 只用于本次发现且可由原站证实的实质新事实，须有 `headline`、`summary`、`source_published_at`、`evidence_url`、稳定的 `event_key`。普通重新读取、网站版式改变和历史资料首次入库不是“今日项目进展”；新资源可作为“今日新入库”单独显示。
5. 生成当日 JSON，必须覆盖本轮开始时全部启用资源；运行 `python app.py import daily-YYYY-MM-DD.json`，合并并保存为当天唯一的 `daily-YYYY-MM-DD.json` 变更记录。核对 `checks` 去重数、各结果数量、SQLite 的 `events`/`runs`、五个页面的资源数量/分类/高亮以及 blocked 时间戳；执行 `python create_seed.py` 同步 `seed.json`，并更新项目 README 的总量、分层数量、开放 BHS / 旅检公告数与当日全量覆盖统计。新发现的具体公告、联系人、过往项目和视频按 `curated-YYYY-MM-DD.json` 的 `items` 结构经 `python app.py curate ...` 导入，须基于当前数据库逐项更新，不能用旧整包覆盖新数据。再重建 `index.html`、`leads.html`、`tenders.html`、`history.html`、`economy.html`。报告变化、新增、可读无变化、blocked 与未尝试数；只有全部启用 ID 均有结果时才可写“全量完成”。

示例结构只供填写，不包含真实消息：

```json
{
  "note": "当天BHS核查批次",
  "checks": [
    {
      "resource_id": 1,
      "outcome": "unchanged",
      "summary": "已核查到的原始材料与上次相同。本次未发现可确认的新BHS公告。"
    }
  ],
  "new_resources": [
    {
      "country": "阿曼", "category": "招标", "title": "请填实际采购项目或入口",
      "url": "https://example.gov.om/tender", "purpose": "跟踪BHS设备采购",
      "access": "公开公告", "frequency": "每日", "priority": "A",
      "source_type": "机构/业主", "summary": "请填写真实的公告范围与阶段。请写明发布日期、截止日期及限制。",
      "summary_status": "pending", "bhs_scope": "monitor", "section": "tender", "stage": "portal",
      "bhs_components": [], "bhs_note": "请说明为什么适合监测BHS",
      "evidence_url": "https://example.gov.om/tender"
    }
  ]
}
```

若在隔离的 GPT 环境无法取得或写回原始文件，应停止写入并说明阻碍，不创建平行数据库。遇到验证码、反爬和付费墙时走人工/正规注册，不绕过限制。统一使用 Asia/Shanghai 日期，区分“今天发现”与“原站今天发布”。
