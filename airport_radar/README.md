# 德利 BHS 资源雷达 · 中东 12 国

机场行李处理系统（BHS）与旅客安检（旅检）的本地研究台账，覆盖叙利亚、黎巴嫩、塞浦路斯、伊拉克、约旦、科威特、沙特阿拉伯、巴林、卡塔尔、阿联酋、阿曼和也门。使用 **CIMC|pteris** 标识，首页与四个子页均可离线打开。

本文件说明数据库口径、分类规则、导入格式与脚本；每日执行记录统一放在仓库根目录的 [CHANGELOG.md](../CHANGELOG.md)。

| 页面 | 关注内容 | 主要分类与筛选 |
| --- | --- | --- |
| [`index.html`](index.html) | 四个工作入口与最值得打开的条目 | 线索 / 招标 / 过往项目 / 经济 |
| [`leads.html`](leads.html) | 未来项目、已知总包、业主采购触达、旅检视频 | BHS / 旅检，设备细分、国家、项目阶段、关键词 |
| [`tenders.html`](tenders.html) | 有编号的具体公告和招标网站目录 | BHS / 旅检，入口类型、国家、访问状态、平台、排序 |
| [`history.html`](history.html) | 历史 BHS 与旅检项目、供应商、可证实的金额/备件 | 12 国矩阵、BHS / 旅检、设备细分、供应商 |
| [`economy.html`](economy.html) | 12 国经济、政治、战略、历史窗口 | 国别概况、经济数据、政治局势、战略政策、历史 |

各页顶部列出 12 国，并用不同背景图区分工作场景。数据库当前 **246 个 URL、240 个启用、6 个归档**；招标类 91 条（启用 89），国别资料 61 条。`curated_items` 现有 **825 条**：国别要闻 546、旅检视频 102、线索 75、过往项目 39、招标公告 35、公开触达 13、入口观察 15。

**线索数量目标尚未达到：**近两年有明确 BHS 范围且仍值得跟踪的独立项目为 **11 / 200**；其中有明确下一步跟进行动的项目 **8 / 50**。另有 5 条近两年的机场扩建、开航或复航线索尚未证实 BHS 包件，单独列为“范围待核”，不用于充数。经采购人原始公告证实仍开放的 BHS 标为 **0**。线索页与公告页默认只显示近两年记录，可切换“全部日期”。旅检视频中不少是区域外的技术案例，供方案和供应商跟进参考，不冒称中东机场实装。

## 数据口径

- 经济页结构：区域概览 → 机场详情 XLSX 下载 → 今日要闻 → 国别卡（国旗 / GDP / 人均 / 增速 / 风险）→ 国家观察入口；每条要闻带原站配图或本地示意图。机场详情为单 sheet 英文表，覆盖 131 座机场（每座一行，12 国，按国家分组；含土耳其 56 座；埃及已拆出至桌面《非洲机场统计.xlsx》），Terminal A-D 四段（A/B 旧表配色，C 绿、D 紫），每段含 CT Count；CT 为第三方估算（1 台/约 90 万人次，按 CI 分摊），表末附国家汇总；Source 列按字段列实际 URL 与核验状态（verified/search_entry/partial/internal/estimate）；Wikipedia 只作检索入口，引用原文回查后才计 verified；逐项审计见各字段 Source 列的核验状态标记与 CHANGELOG 记录。
- `section` 表示前台页面：`lead`、`tender`、`economy`、`hidden`。
- `stage` 表示进度：`tracking`、`planning`、`open`、`closed`、`awarded`、`portal` 等。
- `bhs_scope` 是独立的证据强度，不等于“目前可投标”。

| BHS 关联 | 判定规则 |
| --- | --- |
| `explicit` | 原始公告、业主报告或一手供应商资料明确写出行李系统范围；可为规划、历史合同或过期公告，**不等于目前可投标** |
| `specialized` | BHS 专业厂商或专题资料；单个项目仍须回查采购人 |
| `monitor` | 采购门户、机场网站或项目新闻的监测入口；尚未证实存在 BHS 招标 |
| `context` | 经济、局势、战略、历史和国别资料，没有已确认的 BHS 项目范围 |
| `excluded` | 纯跑道、公路、非 BHS 土建等，归档处理 |

部件标签包括值机托运/自助托运、输送、分拣/转运、到达提取、安检/HBS/EDS、BRS/追踪、控制/集成、维保/升级。搜索支持相关中英阿文词及部分希腊文词。普通航站楼扩建须有原始资料写明行李系统，才可列为明确线索。

前台卡片以短摘要、日期、来源和公开接洽入口为主，长内容在“查看证据”中展开；视频展示平台缩略图并链接原帖，不下载视频。标记只用于当日有证据的实质进展或原站当日发布的证据信号，不能把当天入库的旧公告误认为新标。受限、待核实和没有实际核查不等于没有变化。所有“今日”以 `Asia/Shanghai` 自然日计算。

## 每日更新

机械化覆盖由 [`daily_sweep.py`](daily_sweep.py) 完成：遍历全部 `is_active=1` 资源，记录可读性与正文指纹（SQLite `page_snapshots`），输出 `daily-YYYY-MM-DD.json` 与 `candidates-YYYY-MM-DD.json`；它只写 `blocked` / `unchanged`，不会自动生成 `changed` 事件。首轮 HTTP 读不出的来源，再由可选的 [`browser_fetch.py`](browser_fetch.py) 用真实 Chromium 重读（正文过短、验证码提示、403/429/5xx、超时/连接重置）。需要人工过验证码时用 `--headed --wait`，不在无人值守轮次使用；Playwright 或 Chromium 缺失时自动跳过。

招标层再进一步：可读来源的入口页里挑最多 6 条公告链接跟一层（[`depth_probe.py`](depth_probe.py)），HTTP 读不到用 Chromium 补，命中词须与机场语境相邻 400 字内才算证据，7 天内不重复抓同一链接。资源表带 `region` 字段（[`regions.py`](regions.py)）；当前全部为 `me12`，其他区域在页面顶部显示为空占位，接入时只填数据不改结构。

生成包含 `checks`、`new_resources` 的 JSON 后，可经后台审核导入，或运行：

```bash
python app.py import daily-YYYY-MM-DD.json
python -m unittest discover -s . -p 'test_*.py' -v
```

来源网址去重会忽略 `www.`、末尾斜杠、片段、参数顺序和 `utm_*` 等统计参数，同时保留项目编号等有意义参数；实质变化按 `event_key` 去重。`unchanged` 必须是本次确实核查且说明了结果；`blocked` 不得推断无更新。新增明确 BHS 来源必须填写部件和原始证据。外部扫描器的 CSV/JSON 是候选发现材料，当前导入接口只接收本项目的 `checks` / `new_resources` 格式；须先核对采购人公告、12 国范围、BHS 部件和截止日期，再转换导入。

当前**尚未启用自动定时执行**；任务应读取最新版 `radar.sqlite3` 和代码，更新原库后重建五页，不能每天从 `seed.json` 重新开始。`seed.json` 只作为首次建库底稿，已有数据库时不要删除或覆盖。

## 招标口径与呈现

- 招标相关性由 [`tender_scope.py`](tender_scope.py) 判定：公告须写明 BHS/HBS、行李输送与分拣、值机托运、行李提取转盘、EDS/ETD/CT 等设备范围；“机场/航站楼”只是场景，不作为入选理由。人工搬运与行李服务特许走否决词。
- 在招条目必须同时给 `details.official_notice_url` 与 `deadline`；已截止/过往条目照实写 `status='closed'` 并给旧的 `first_seen`，只进“具体公告”与统计，不污染“今日更新”。
- 招标页顶部三格口径为「今日更新（只算在招）/ 官方仍开放 BHS 标 / 已截止（累计）」。
- 聚合站只用于发现；开放状态必须回采购人原公告和截止日期核对。采购入口不算具体招标。

配图规则：来源页有可用 `og:image` 就用原图；没有则 [`thumbs.py`](thumbs.py) 生成国旗牌（品牌底色 + 国旗 + 国名 + 发布方 + 「来源页无配图」），不再出现字母块占位。国旗素材在 `thumbs/flags/{iso}.png`，`site.js` 的国别入口同样直接引用。招标与过往项目卡片不配图。

国别页采用“先图后文”：KPI 一格一个大数字，口径与括号依据缩到小字；行政区划由 [`country_maps.py`](country_maps.py) 用 Natural Earth `admin1` 生成 `assets/maps/{iso}.svg` 分色地图加省份图例；机场表覆盖该国全部机场，列为“机场 / 代码（IATA·ICAO）、建成年份、业主、运营与说明”，缺失写“待核实”。长篇国别说明拆成要点，其余收进 `<details>`。

机场数据存在 `country_profiles.payload.major_airports`，每条字段 `name_zh / name_en / iata / icao / opened / owner / operator / pax / type / bhs / note / sources`；军用、停用机场保留并打标签，不与管理民航客流的口径混算。

## 文件与部署

`app.py` 提供本地 HTTP 接口与静态重建；`storage.py` 管理 SQLite、导入与去重；`bhs_taxonomy.py` 提供分类和词表；`site.template.html`、`site.js` 与 `hero-*.svg` 生成五页；`admin.html` 是维护界面；`radar.sqlite3` 是当前台账。Logo 为用户提供的原图。

公开仓库不要提交 `.admin_token`、登录凭证或受限招标文件。部署至公司内网前需接入企业身份认证、TLS、权限、审计和备份；遇到验证码、登录或付费限制时使用正规注册或人工核查。

## 每日脚本

| 脚本 | 用途 |
|---|---|
| `daily_sweep.py` | 全量覆盖扫描，产出 `daily-日期.json` / `candidates-日期.json`；禁止抽样替代全量 |
| `browser_fetch.py` | Chromium 渲染兜底，处理正文过短、验证码提示、403/429/5xx、超时 |
| `depth_probe.py` | 招标入口链接跟随一层，命中词须与机场语境相邻 |
| `macro_scan.py` | 宏观线索播种：Google News RSS + MEED / Zawya / Airport Technology / GCR |
| `news_scan.py` | 12 国国别要闻采集 |
| `video_scan.py` | 旅检视频候选、去重与导入 |
| `paid_fetch.py` | ZenRows 付费通道：普通、`--render`、`--premium --country` |
| `paid_tender_scan.py` | 卡塔尔 Monaqasat、约旦 CARC 本国住宅代理采集 |
| `tendersarabia_scan.py` | TendersArabia 中东列表采集 |
| `link_health.py` | 复查用户报告的失效链接；`--apply` 时停用来源、替换证据、无替代则删除线索 |
| `thumbs.py` | 卡片配图，抓 `og:image`，缺图用国旗牌；只缓存到 `thumbs/`，不入库 |
| `app.py` | `rebuild` 出静态页、`import` 导入核查结果、`curate` 导入研究结论、`serve` 本机服务 |

## 离线查看与本地维护

直接双击五个 HTML 文件即可阅读当前快照及打开来源、视频链接；离线页面不会自行抓取更新。

```bash
cd airport_radar
python app.py serve --port 8765
```

访问 `http://127.0.0.1:8765/`、`/leads.html`、`/tenders.html`、`/history.html`、`/economy.html` 和 `/admin.html`。后台可维护来源、每日核查结果和证据 JSON，保存后自动重建。
