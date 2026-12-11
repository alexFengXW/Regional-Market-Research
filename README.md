# Regional Market Research · 德利 BHS 资源雷达

中东 12 国机场行李处理系统（BHS）与旅客安检（旅检）项目台账，覆盖叙利亚、黎巴嫩、塞浦路斯、伊拉克、约旦、科威特、沙特阿拉伯、巴林、卡塔尔、阿联酋、阿曼和也门。平台把公开来源采集成可核查的线索、招标、过往项目与经济要闻，生成一套可直接打开的离线 HTML 快照，并用 SQLite 保存全部证据链。

页眉采用 CIMC|pteris 标识。仓库公开，只放公开来源与站点代码，不放口令、客户资料或受限文件。

## 平台构成

| 层 | 组成 | 作用 |
| --- | --- | --- |
| 数据层 | `airport_radar/radar.sqlite3` | 唯一现状基准。`resources` 存监测来源，`curated_items` 存线索/招标/视频/要闻/过往项目，`country_profiles` 存 12 国档案，`tracked_items` 存人工归档，`link_reports` 存链接反馈，`tender_access` 存招标入口探测结果 |
| 采集层 | `airport_radar/*.py` | HTTP 抓取、Chromium 渲染、链接跟随、关键词判定、招标采集、视频与要闻采集、死链复查、ZenRows 付费通道 |
| 展示层 | `airport_radar/*.html` | 首页、线索、招标、过往项目、经济五页 + 12 个国别页；`app.py rebuild` 从数据库重新生成 |
| 服务层 | `airport_radar/app.py` | 本地预览与后台维护；`/admin.html` 可改来源、核查结果和证据 JSON，写入后自动重建 |
| 分发层 | GitHub `alexFengXW/Regional-Market-Research` | 只推站点、数据库和缩略图；推送令牌从本机密钥文件读取，不写入仓库 |

当前库内有 **207 个来源 URL、201 个启用**，其中招标类 78 条、启用 76 个；证据台账 **377 条**（国别要闻 195、线索 48、旅检视频 50、过往项目 32、招标公告 30、公开触达 13、入口观察 9）。

| 页面 | 用途 |
| --- | --- |
| [首页](airport_radar/index.html) | 四类工作入口、今日更新、值得打开的原始来源 |
| [线索](airport_radar/leads.html) | BHS / 旅检细分筛选、项目阶段、业主与总包公开触达，附视频线索 |
| [招标](airport_radar/tenders.html) | 有编号的具体公告、招标网站目录、按入口类型/国家/访问状态筛选，支持归档跟踪 |
| [过往项目](airport_radar/history.html) | 12 国装机矩阵、供应商、部件、可核合同金额与备件信息 |
| [经济](airport_radar/economy.html) | 按国家、经济数据、政治局势、发展战略和历史浏览来源 |

五页是离线 HTML 快照，外部来源与视频需联网。**当前没有经官方公告证实仍开放的 BHS / 旅检设备标**；历史项目和已截止公告会明确标注，不把采购入口当成具体招标。

## 每日任务追踪什么、追踪多少

日更不是“有更新就写”，而是每天把固定范围全部跑一遍，再按证据门槛决定入库。数量是下限，不是凑数目标；达不到要在摘要里报差额和原因。

| 追踪项 | 口径 | 每日目标 | 说明 |
| --- | --- | --- | --- |
| 来源全量扫描 | `resources.is_active=1` 的全部 URL | 201 / 201，不抽样 | 禁止 `--limit`、`--ids` 代替全量；跳过必须点名。首轮 HTTP，读不出再用 Chromium 兜底 |
| 项目线索 | `kind='lead_opportunity'` | ≥20 条净新增 | 必须能回到原始报道或业主/总包公告；范围、阶段、金额未披露就写“未披露” |
| 过往项目 | `kind='historical_project'` | ≥20 条净新增 | `item_key` 去重；每条要有可打开原文和授标/投运年份；运维续约标 `renewed`，只授标未投运标 `awarded` |
| 旅检视频 | `kind='video'` | ≥10 条 | 只收能看出机场旅检场景的部署、扩建、法规内容；讲解、测评、排队吐槽类剔除 |
| 国别要闻 | `kind='country_news'` | 12 国 × 5 条 = 60 条 | 每国单独采集，优先通讯社、民航局、机场与主流媒体 |
| 新增监测来源 | `resources` 新增 | ≥5 条 / 日 | 新来源次日起自动进入全量扫描，库量滚动递增 |
| 招标 | `section='tender'` + 聚合站 + 机场官网/媒体 + 本国住宅代理站 | 不设上限，全部跑完 | 聚合站只作发现入口，命中后必须回采购人原公告；开放标为 0 也要说明扫了哪些平台 |
| 链接与死链 | `link_reports` / `removed_links` | 当日闭环 | 403 不当死链；打不开先换通道，确认失效才停用或删除，原件留档 |

硬性优先级：**准确度 > 全面性 > 时效性 > 篇幅**。没有证据就写“待核实”，不用旧闻、聚合站条目或无关土建补位。招标只认公告本身写明的 BHS / 旅检范围；塔台、幕墙、广播、电力增容等机场工程标 `outside_scope`。

## 爬虫与采集流程

平台本身不绑死某一个爬虫软件：采集脚本负责“把页面变成结构化证据”，站点只读数据库。换爬虫、换语言、换调度器，只要写入同样的表或 JSON 字段，展示层不用改。

一次完整日更的顺序：

1. **同步**：`git pull --ff-only`，确认本地库与远端一致。
2. **全量扫描**：`daily_sweep.py` 逐条打开启用来源，记录 HTTP 状态、正文指纹、关键词命中和受限类型；HTTP 读不出的来源交给 `browser_fetch.py`（Chromium）再读一次。
3. **链接跟随**：`depth_probe.py` 对入口页跟一层公告链接，遵守 robots.txt，`link_seen` 去重 7 天；只有关键词与机场语境相邻才算证据。
4. **候选复核**：候选条目逐条回原公告/原报道核对，范围、编号、截止日、金额必须能在原文找到；聚合站条目不能直接入库。
5. **分类入库**：线索、招标、视频、要闻、过往项目分别写 `curated_items`；来源写 `resources`；链接反馈写 `link_reports`。
6. **受限处理**：Cloudflare、图形验证码、连接失败才弹可见浏览器人工过验证（`captcha_open.py`）；登录墙、IP 硬拦截、动态渲染、死链不弹窗，直接归类并记录原因。
7. **重建与推送**：`python app.py rebuild` 生成五页和 12 国页，再按模板提交数据库、HTML 与缩略图。

**与外部爬虫软件结合的方式**：

- 已有爬虫可以把结果写成 `curated_items` 对应字段的 JSON，或用 `seed.json` 的导入格式进库；`app.py rebuild` 不关心数据由哪个爬虫产生。
- 需要人工判断的站点，可以用 `captcha_open.py` 弹出可见 Chrome，人过验证后脚本自动抓正文并写回当天候选，不需要重新跑全量。
- 站点后台 `/admin.html` 可直接维护来源和证据 JSON，适合小批量补录。
- 不建议把外部爬虫的原始 HTML 直接塞进库；入库前必须过关键词、机场语境和原文核对三道闸门。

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

## ZenRows 如何用来跳过验证

ZenRows 只作为**传输通道**，不改变证据标准：它把被 Cloudflare、机房 IP 封锁或 JS 渲染卡住的页面取回来，内容仍要回原站/原公告核对。

本机通过 `airport_radar/paid_fetch.py` 调用，Key 从 `~/.wpscomate/agent/secrets/zenrows_key.txt` 读取，不写入仓库。

| 模式 | 参数 | 适用 | 成本 |
| --- | --- | --- | --- |
| 普通抓取 | `--provider zenrows --url U --out F` | 普通 403、轻量反爬 | 约 5 credits / 页 |
| JS 渲染 | 加 `--render` | 动态列表、Cloudflare 挑战页 | 约 5 credits / 页 |
| 本国住宅代理 | 加 `--premium --country qa`（或 `jo` / `sa`） | 只认本国 IP 的政府门户 | 约 10–25 credits / 页 |

已接入的典型场景：

- **TendersOnTime**：Cloudflare 硬拦，走 `--render` 取 48 个行业/国别页。
- **TendersArabia**：用 ZenRows 取中东列表页，关键词命中后回原公告。
- **卡塔尔 Monaqasat / 约旦 CARC**：普通代理和 `js_render` 都 422，只有 `premium_proxy` + 本国 `proxy_country` 才返回 200；固定由 `paid_tender_scan.py` 跑。
- **科威特 CAPT**：首页可读，但开标/预招标列表是动态页，按入口分别探测。

ZenRows 也过不去的，必须如实记录，不能写成“无招标”：

- **沙特 Etimad**：返回 `REQS004 target URL is not allowed`，本机与住宅代理均不通。
- **约旦 JONEPS**：WAF 直接拒服务，`js_render` + 住宅代理仍 422。
- **沙特 GACA**：旧招标页重定向首页，招标统一走 Etimad。
- **迪拜 DABID、利雅得机场供应商门户**：HTTP 401，需要供应商账号。
- **阿布扎比机场 Open Tenders、迪拜 DAEP open-contracts**：JS 空壳，正文不足，需登录或专用接口。

## 我们在哪个平台沟通、用什么模型

| 项 | 说明 |
| --- | --- |
| 沟通平台 | **WPS 客户端内的 WPS Comate 对话框**。每天在本机会话说“跑今天的雷达”，助手自动加载日更技能并按流程执行 |
| 执行助手 | **WPS Comate（金山办公）**，运行在用户本机，可读写本地仓库、启动 Chromium、调用本机密钥 |
| 模型 | WPS Comate 当前默认模型，随 WPS 客户端版本升级；仓库不锁定具体模型版本，换版本不影响数据与脚本 |
| 分工 | 用户确认方向、提供账号/验证与最终判断；助手负责采集、核对、入库、重建、推送和报缺口 |
| 不用的环境 | 云端数字员工（Studio）只能读云端环境，拿不到本地 `radar.sqlite3`、`secrets/` 和已登录 Chrome，已停止作为执行环境 |

需要本机具备三样东西：仓库在 `$HOME/.wpscomate/agent/projects/bhs-radar`（或设 `BHS_RADAR_REPO`）、GitHub 推送令牌、可启动的 Chrome。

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

`radar.sqlite3` 是当前台账，`seed.json` 只用于首次建库，**切勿用底稿覆盖已维护数据库**。当前没有启用自动执行的每日任务，日更由本机会话触发；云端专家版本不再发布。

仓库公开，请勿提交口令或受限资料；公司内网部署需接入企业认证、TLS、权限和备份。

## 相关文档

- [更新日志](CHANGELOG.md)：按日期倒序的日更、改版与排障记录
- [项目说明](airport_radar/README.md)：数据库字段、导入格式与判定细节
- [每日运行手册](airport_radar/DAILY_RUNBOOK.md)：命令级操作步骤
- [每日任务说明](airport_radar/DAILY_TASK_PROMPT.md)：给执行助手的任务约束
