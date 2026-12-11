# Regional Market Research · 德利 BHS 资源雷达

中东 12 国机场行李处理系统（BHS）与旅客安检（旅检）项目台账，覆盖叙利亚、黎巴嫩、塞浦路斯、伊拉克、约旦、科威特、沙特阿拉伯、巴林、卡塔尔、阿联酋、阿曼和也门。本平台将公开来源采集为可核查的线索、招标、过往项目与经济要闻，生成可直接打开的离线 HTML 快照，并使用 SQLite 保存全部证据链。

页眉采用 CIMC|pteris 标识。仓库公开，只放公开来源与站点代码，不放口令、客户资料或受限文件。

本文说明平台构成、日更指标、采集流程与运行环境；逐日执行记录见 [CHANGELOG.md](CHANGELOG.md)。

## 平台构成

- **数据层**：`airport_radar/radar.sqlite3` 是唯一现状基准。`resources` 存监测来源，`curated_items` 存线索/招标/视频/要闻/过往项目，`country_profiles` 存 12 国档案，`tracked_items` 存人工归档，`link_reports` 存链接反馈，`tender_access` 存招标入口探测结果。
- **采集层**：`airport_radar/*.py` 负责 HTTP 抓取、Chromium 渲染、链接跟随、关键词判定、招标采集、视频与要闻采集、死链复查、ZenRows 付费通道。
- **展示层**：`airport_radar/*.html` 是首页、线索、招标、过往项目、经济五页 + 12 个国别页；`app.py rebuild` 从数据库重新生成。
- **服务层**：`airport_radar/app.py` 提供本地预览与后台维护；`/admin.html` 可改来源、核查结果和证据 JSON，写入后自动重建。
- **分发层**：GitHub `alexFengXW/Regional-Market-Research` 只推站点、数据库和缩略图；推送令牌从本机密钥文件读取，不写入仓库。

当前库内有 **207 个来源 URL、201 个启用**，其中招标类 78 条、启用 76 个；证据台账 **377 条**（国别要闻 195、线索 48、旅检视频 50、过往项目 32、招标公告 30、公开触达 13、入口观察 9）。

| 页面 | 用途 |
| --- | --- |
| [首页](airport_radar/index.html) | 四类工作入口、今日更新、值得打开的原始来源 |
| [线索](airport_radar/leads.html) | BHS / 旅检细分筛选、项目阶段、业主与总包公开触达，附视频线索 |
| [招标](airport_radar/tenders.html) | 有编号的具体公告、招标网站目录、按入口类型/国家/访问状态筛选，支持归档跟踪 |
| [过往项目](airport_radar/history.html) | 12 国装机矩阵、供应商、部件、可核合同金额与备件信息 |
| [经济](airport_radar/economy.html) | 按国家、经济数据、政治局势、发展战略和历史浏览来源 |

五个页面为离线 HTML 快照，外部来源与视频需联网。**当前没有经官方公告证实仍开放的 BHS / 旅检设备标**；历史项目和已截止公告会明确标注，不把采购入口当成具体招标。

## 日更范围与指标

日更以固定范围的全量核查为基础，按证据门槛决定入库。数量为下限，不以凑数为目标；未达到时在摘要中说明差额与原因。

- **来源全量扫描 · 201 / 201**：`resources.is_active=1` 的全部 URL。首轮 HTTP，读不出再用 Chromium 兜底；禁止 `--limit`、`--ids` 代替全量，跳过必须点名。
- **项目线索 · 每日 ≥20 条净新增**：`kind='lead_opportunity'`。必须能回到原始报道或业主/总包公告；范围、阶段、金额未披露就写“未披露”。
- **过往项目 · 每日 ≥20 条净新增**：`kind='historical_project'`，`item_key` 去重。每条要有可打开原文和授标/投运年份；运维续约标 `renewed`，只授标未投运标 `awarded`。
- **旅检视频 · 每日 ≥10 条**：`kind='video'`。只收能看出机场旅检场景的部署、扩建、法规内容；讲解、测评、排队吐槽类剔除。
- **国别要闻 · 每日 12 国 × 5 条 = 60 条**：`kind='country_news'`。每国单独采集，优先通讯社、民航局、机场与主流媒体。
- **新增监测来源 · 每日 ≥5 条**：`resources` 新增。新来源次日起自动进入全量扫描，库量滚动递增。
- **招标 · 不设上限，全部跑完**：`section='tender'` + 聚合站 + 机场官网/媒体 + 本国住宅代理站。聚合站只作发现入口，命中后必须回采购人原公告；开放标为 0 也要说明扫了哪些平台。
- **链接与死链 · 当日闭环**：`link_reports` / `removed_links`。403 不当死链；打不开先换通道，确认失效才停用或删除，原件留档。

硬性优先级：**准确度 > 全面性 > 时效性 > 篇幅**。没有证据就写“待核实”，不用旧闻、聚合站条目或无关土建补位。招标只认公告本身写明的 BHS / 旅检范围；塔台、幕墙、广播、电力增容等机场工程标 `outside_scope`。

## 采集方式

本平台目前未接入现成爬虫软件作为采集入口。日常由 WPS Comate 会话接收任务，执行助手通过搜索引擎、来源网站、浏览器渲染和本机 Python 脚本完成检索、核对与入库。脚本承担批量请求、解析和写库，不提供独立软件界面。

一次检索按以下顺序进行：

1. **发现来源**：通过搜索引擎、行业聚合站、机场与民航局官网、业主和总包公告找到候选页面。
2. **回到原页**：聚合站只用于发现，范围、编号、截止日期、金额须在采购人公告或业主通稿中找到；找不到就标记“待核实”或剔除。
3. **处理访问限制**：普通页面直接请求；动态页使用 Chromium 渲染；Cloudflare 挑战或仅接受本国 IP 的站点，按情况使用可见浏览器或 ZenRows 通道。
4. **写入与重建**：核对后的条目写入 SQLite，重建五页和 12 个国别页，按模板推送 GitHub。
5. **说明缺口**：未达到数量指标时记录差额与原因，不以旧闻或无关条目补位。

采集脚本与展示层解耦：脚本将页面转换为结构化证据，站点只读取数据库；更换检索方式或解析脚本时，只要字段一致，展示层无需修改。

## 采集流水线

一次完整日更的顺序：

1. **同步**：`git pull --ff-only`，确认本地库与远端一致。
2. **全量扫描**：`daily_sweep.py` 逐条打开启用来源，记录 HTTP 状态、正文指纹、关键词命中和受限类型；HTTP 读不出的来源交由 `browser_fetch.py`（Chromium）再次读取。
3. **链接跟随**：`depth_probe.py` 对入口页跟一层公告链接，遵守 robots.txt，`link_seen` 去重 7 天；只有关键词与机场语境相邻才计为证据。
4. **候选复核**：候选条目逐条回到原公告或原报道核对，范围、编号、截止日期、金额必须能在原文找到；聚合站条目不得直接入库。
5. **分类入库**：线索、招标、视频、要闻、过往项目分别写入 `curated_items`；来源写入 `resources`；链接反馈写入 `link_reports`。
6. **受限处理**：Cloudflare、图形验证码、连接失败才弹出可见浏览器进行人工验证（`captcha_open.py`）；登录墙、IP 硬拦截、动态渲染、死链不弹窗，直接归类并记录原因。
7. **重建与推送**：`python app.py rebuild` 生成五页和 12 个国别页，再按模板提交数据库、HTML 与缩略图。

**数据写入与人工补录**：

- 批量结果可按 `curated_items` 对应字段写为 JSON，或使用 `seed.json` 的导入格式；`app.py rebuild` 不依赖数据的生成方式。
- 需要人工判断的站点，可使用 `captcha_open.py` 弹出可见 Chrome，验证通过后脚本自动抓取正文并写回当天候选，无需重新执行全量。
- 站点后台 `/admin.html` 可直接维护来源和证据 JSON，适用于小批量补录。
- 原始 HTML 不直接入库；入库前须通过关键词、机场语境和原文核对三道校验。

常用命令：

```bash
cd airport_radar
python daily_sweep.py                 # 全量来源扫描
python browser_fetch.py --help        # Chromium 兜底
python video_scan.py --plan           # 旅检视频候选
python paid_tender_scan.py --sources monaqasat,carc --detail
python app.py rebuild                 # 重建站点
python app.py serve --port 8765       # 本地预览 + 后台
```

## ZenRows 的使用方式

ZenRows 作为传输通道使用，不改变证据标准：其作用是将被 Cloudflare、机房 IP 封锁或 JS 渲染限制的页面取回，内容仍须回到原站或原公告核对。

本机通过 `airport_radar/paid_fetch.py` 调用，Key 从 `~/.wpscomate/agent/secrets/zenrows_key.txt` 读取，不写入仓库。

- **普通抓取**：`--provider zenrows --url U --out F`；适用于普通 403、轻量反爬；约 5 credits / 页。
- **JS 渲染**：增加 `--render`；适用于动态列表、Cloudflare 挑战页；约 5 credits / 页。
- **本国住宅代理**：增加 `--premium --country qa`（或 `jo`、`sa`）；适用于仅接受本国 IP 的政府门户；约 10–25 credits / 页。

已接入的典型场景：

- **TendersOnTime**：Cloudflare 硬拦，使用 `--render` 获取 48 个行业与国别页。
- **TendersArabia**：通过 ZenRows 获取中东列表页，关键词命中后回到原公告核对。
- **卡塔尔 Monaqasat / 约旦 CARC**：普通代理与 `js_render` 均返回 422，仅 `premium_proxy` 加本国 `proxy_country` 可返回 200；由 `paid_tender_scan.py` 固定执行。
- **科威特 CAPT**：首页可读，开标与预招标列表为动态页，按入口分别探测。

ZenRows 仍无法处理的站点须如实记录，不得写成“无招标”：

- **沙特 Etimad**：返回 `REQS004 target URL is not allowed`，本机与住宅代理均不通。
- **约旦 JONEPS**：WAF 直接拒绝服务，`js_render` 加住宅代理仍返回 422。
- **沙特 GACA**：旧招标页重定向至首页，招标统一通过 Etimad 发布。
- **迪拜 DABID、利雅得机场供应商门户**：HTTP 401，需要供应商账号。
- **阿布扎比机场 Open Tenders、迪拜 DAEP open-contracts**：JS 空壳，正文不足，需要登录或专用接口。

## 开发与日常维护环境

| 项 | 说明 |
| --- | --- |
| 调度入口 | WPS 客户端内的 WPS Comate 会话。日更指令在会话中下达，执行助手按技能清单调用本机脚本 |
| 执行助手 | WPS Comate（金山办公），运行于本机，可读写本地仓库、启动 Chromium、调用本机密钥 |
| 模型 | WPS Comate 当前默认模型，随 WPS 客户端版本升级；仓库不记录具体版本，模型变更不影响数据与脚本 |
| 分工 | 业务侧确认方向、提供账号与验证、进行最终判断；执行助手负责采集、核对、入库、重建、推送与缺口说明 |
| 不采用的环境 | 云端数字员工（Studio）无法访问本地数据库、密钥与已登录浏览器，未作为执行环境 |

运行前提：仓库位于 `$HOME/.wpscomate/agent/projects/bhs-radar`（或设置 `BHS_RADAR_REPO`），具备 GitHub 推送令牌，并可启动 Chrome。

## 本地运行与维护

Python 3.10+，核心扫描只用标准库；浏览器兜底需要 Playwright + Chromium（缺省时自动跳过）。

```bash
cd airport_radar
python app.py serve --port 8765
```

浏览 `http://127.0.0.1:8765/` 和 `/admin.html`。后台可维护来源、每日核查结果，以及公告、项目、联系人和视频的证据 JSON；写入后自动重建五页。

```bash
cd airport_radar
python -X utf8 -u app.py rebuild
python -m unittest discover -s . -p 'test_*.py' -v
```

`radar.sqlite3` 是当前台账，`seed.json` 仅用于首次建库，**不得使用底稿覆盖已维护数据库**。平台当前未启用自动定时任务，日更由本机会话触发；云端专家版本不再发布。

仓库公开，不得提交口令或受限资料；公司内网部署需接入企业认证、TLS、权限和备份。

## 相关文档

- [更新日志](CHANGELOG.md)：按日期倒序的日更、改版与排障记录
- [项目说明](airport_radar/README.md)：数据库字段、导入格式与判定细节
- [每日运行手册](airport_radar/DAILY_RUNBOOK.md)：命令级操作步骤
- [每日任务说明](airport_radar/DAILY_TASK_PROMPT.md)：执行助手的任务约束
