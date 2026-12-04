# 可用于后续 GPT 定时任务的指令：12 国 BHS 资源雷达

每天北京时间 09:00 对《中东12国 BHS 项目与资源雷达》执行一次核查。范围：叙利亚、黎巴嫩、塞浦路斯、伊拉克、约旦、科威特、沙特、巴林、卡塔尔、阿联酋、阿曼、也门及跨区域来源。取得**上一版**数据库、首页 HTML 和完整项目包；把数据库和首页放到项目目录，分别命名 `radar.sqlite3`、`index.html`。绝不可用 `seed.json` 覆盖已维护的数据库。

## 范围与搜索

只把**原始公告、业主报告或供应商一手资料明确写明行李系统范围**的项目列为 `bhs_scope: "explicit"`。涵盖值机托运/自助行李托运、输送、分拣/转运、到达提取、托运行李安检 HBS/EDS、BRS/追踪、PLC/SCADA/控制集成、维保/升级。BHS 专业网站/供应商专题列为 `specialized`；政府采购、机场或采购门户在未发现具体 BHS 公告时列为 `monitor`，只当检索入口；机场战略/经济/局势资料列为 `context`，默认不展示。跑道、公路、停机坪、货运道路、停车场、单独商业服务和未披露 BHS 的普通航站楼土建列为 `excluded` 并归档。不能因页面出现“机场扩建”就推断包含行李处理系统。

按国家、机场/采购人、部件组合检索中文、英文、阿文及塞浦路斯可用希腊文词。例如 `baggage handling system / BHS / 行李处理系统 / نظام مناولة الأمتعة`；`hold baggage screening / HBS / EDS / فحص الأمتعة`；`baggage conveyor / سيور الأمتعة`；`self bag drop / SBD`；`sortation / sorter / early baggage storage`；`baggage reclaim / carousel`；`baggage reconciliation / BRS`；`PLC / SCADA / controls`；`maintenance / O&M / upgrade`。也可查 `CPV 34961000`、`34961100`、`38581000`，但编码匹配仅为候选，必须核实公告正文。通过聚合站发现的项目回溯采购人公告；当前看不到原站时，标注访问限制，保留待核查，不伪装为已确认招标。

## 每日执行

1. 逐条核查数据库中所有仍启用的 BHS 项目、专业来源和监测入口，A 级深入核查，B/C 轻巡检；另对背景资料做必要的市场巡检。无法核查的条目保留原 `checked_at`，在结果中列出未核查数量。不要把访问失败写成无变化。
2. 搜索新增的**BHS 直链**、设备采购公告和可长期检索 BHS 的权威采购入口，与现有 URL 去重。新链接须写 `bhs_scope`、`bhs_components`（可空，若只是监测入口）、`bhs_note`、摘要和证据；不用跑道、公路及泛机场建设聚合链接填充数量。
3. 对核实过的来源更新 2—3 句摘要：项目写采购人、编号、BHS 部件、当前阶段、公告/截止日期和证据；规划写报告年份及实施状态；历史授标明确“已授标/过期”。如当日确实无可确认变化，在摘要里说明本次核查结果；未能访问写 `blocked`，不能断言无更新。
4. `changed` 只用于本次发现且可由原站证实的实质新事实，须有 `headline`、`summary`、`source_published_at`、`evidence_url`、稳定的 `event_key`。普通重新读取、网站版式改变和历史资料首次入库不是“今日项目进展”；新资源可作为“今日新入库”单独显示。
5. 生成 JSON，运行 `python app.py import daily-YYYY-MM-DD.json`。核对输出数量、SQLite 的 `events`/`runs`、首页 BHS 范围和今日高亮；将更新后的数据库、首页 HTML 保存回**原有持久文件的新版本**。报告实质变化、新增、无变化、受限、未核查数和代表性原始证据。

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
      "summary_status": "pending", "bhs_scope": "monitor",
      "bhs_components": [], "bhs_note": "请说明为什么适合监测BHS",
      "evidence_url": "https://example.gov.om/tender"
    }
  ]
}
```

若在隔离的 GPT 环境无法取得或写回原始文件，应停止写入并说明阻碍，不创建平行数据库。遇到验证码、反爬和付费墙时走人工/正规注册，不绕过限制。统一使用 Asia/Shanghai 日期，区分“今天发现”与“原站今天发布”。
