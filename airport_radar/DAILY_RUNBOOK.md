# 每日自动化运行手册（BHS / 旅检雷达）

本文件是每日定时任务的**唯一操作说明**。执行定时任务的 agent 没有历史对话记忆，按本文件顺序执行即可。

## 0. 环境与不变项

| 项 | 值 |
| --- | --- |
| 本地仓库 | 见定时任务提示词中的仓库路径，分支 `main` |
| 数据库 | `airport_radar/radar.sqlite3`（唯一现状基准，禁止用 `seed.json` 覆盖） |
| 区域 | 当前仅 `region='me12'`（中东 12 国）；非洲/欧洲/亚太/中亚/美洲为占位，新增来源时写对应 region 即可 |
| 远端 | `https://github.com/alexFengXW/Regional-Market-Research.git` |
| 推送令牌 | 读取 `~/.wpscomate/agent/secrets/github_token`（纯文本，仅令牌本体），**禁止**写入仓库任何文件 |
| 工作日历 | Asia/Shanghai，`date +%F` 为当日日期 |
| Python | 3.10+；核心扫描仅标准库。可选 Playwright + Chromium 用于浏览器兜底（缺就自动跳过） |

## 1. 同步仓库

```bash
cd <repo>
git checkout main
git pull --ff-only origin main
```

若 `git pull` 因本地改动失败：**停止**，不要 `reset --hard`、不要丢弃任何改动，直接报告冲突文件。

## 2. 全量覆盖扫描（机械层）

> **硬性要求：每一次「平台周期性更新」都必须跑完全部启用链接，一条不漏。**
> - 禁止用 `--limit`、`--ids`、抽样或分批替代全量；`--ids` 只用于事后补人工验证，不能当作当日更新。
> - 等待时间不设上限：站点慢就等，宁可整轮跑 30 分钟以上，也不要因为超时跳过来源。
> - 跑完必须核对 `readable + blocked == 启用总数`；不符就先补跑，不允许带着缺口更新平台。
> - 顺序固定：全量 HTTP → 浏览器兜底 → 链接跟随 → 人工验证（有需要时），四段都做完才允许导入。

```bash
cd airport_radar
python daily_sweep.py
```

产物：

- `daily-YYYY-MM-DD.json`：当日**全部启用资源**各一条 `checks`（`blocked` 或 `unchanged`）。
- `candidates-YYYY-MM-DD.json`：需人工/AI 复核的候选（正文指纹变化或命中 BHS/旅检关键词）。
- SQLite `page_snapshots` 表：来源内容指纹，用于次日比对，不覆盖 `resources`。

脚本退出码：`0` 覆盖完整；`1` 用了 `--limit`/`--ids` 的部分运行；`2` 覆盖数不符。**非 0 时不要导入**，先报告。

### 2.1 浏览器兜底（默认开启）

HTTP 读完后再跑一轮：只针对 `needs_browser()` 判为可救的受限来源（正文过短、验证码提示、403/429/5xx、超时/连接重置），用真实 Chromium 重读一次，能读到就按 `readable` 计并参与指纹比对。

- 耗时：约 5–6 分钟（179 条全量，HTTP 段 + 浏览器段 + 链接跟随）；
- 关闭：`python daily_sweep.py --no-browser`（纯标准库环境自动等价于此）；
- 并发/超时：`--browser-workers 4`、`--browser-timeout 30`；
- Chromium 运行时查找顺序：`PLAYWRIGHT_BROWSERS_PATH` → 仓库下 `.browsers/` → `%LOCALAPPDATA%\ms-playwright`（`.browsers/` 已 gitignore，不要提交）。

### 2.2 链接跟随（一层，替代旧爬虫的 depth=1）

招标门户的入口页通常只有标题，范围、编号、截止日在详情页。扫描结束后对 `section=tender` 且可读的来源，从已抓到的 HTML 里挑最多 6 条"像公告"的链接（锚文本或 URL 命中 tender/bid/rfq/notic/مناقصة…，排除登录/隐私/关于等噪声），按 robots.txt 放行情况逐条读取；读不到再用 Chromium 补一次。

- 产物：`deep-YYYY-MM-DD.json`（含 `parent_resource_id`、命中词、上下文片段）；
- 去重：`link_seen` 表记录已读链接，7 天内不重复抓取；同一 URL 被多个门户引用只读一次；
- 判定：命中词必须与机场语境（airport/terminal/طيران/مطار/baggage）相邻 400 字内，否则判为噪声——避免把"影像设备""公路养护"这类含 x-ray 的无关公告当成 BHS；
- 关闭：`--depth 0`（全量更新时**不要关闭**）。

### 2.3 人工验证重试（Cloudflare / 验证码必须回传给用户）

扫描结尾若出现「人工验证待办 N 条」，说明这些站点被挑战页拦住——**不是没更新，也不是死链**。

```bash
python captcha_open.py --file challenges-YYYY-MM-DD.json --wait 600
# 用户点完验证后，脚本输出 captcha-resolved-YYYY-MM-DD.json
python daily_sweep.py --ids <resolved_ids> --no-browser
```

要点：
- 有头窗口用固定 profile（`.browsers/captcha-profile`），`cf_clearance` 才不会过完就丢；
- 回扫只跑通过验证的那批 ID，结果并回当天 `daily-*.json` / `candidates-*.json`；
- 未通过的保持 `blocked`，明天再试，不删源、不写成「无变化」；
- 定时任务无人值守时，也必须把队列清单和上面两条命令写进日报，明确提示需要人工点一下。

## 2.4 宏观线索补搜（每日至少 3 条）

1. `python macro_scan.py --days 10`：抓 Google News RSS + 行业媒体（MEED / Zawya / Airport Technology / GCR）喂候选，输出 `macro-YYYY-MM-DD.json`。
2. 用检索工具再补 3–6 组关键词（12 国 × 机场扩建 / 行李系统 / 安检招标，含 CPV 34961000、34961100、38581000）。
3. 目标：**当日经核实的有效线索 ≥ 3 条**（新来源或新项目均可），每条必须有可打开的原文链接 + 发布日期。
4. 不足 3 条时，换国家、换语种（阿语/英语）、换采购平台再搜一轮；仍然不足，如实写「今日全网无新增可核实线索」，**禁止用聚合站条目、无日期通稿或旧闻凑数**。
5. 入库：新来源走 `import`，研究结论走 `curate`；新增来源只算来源补充，**不计入「今日实质进展」**。

## 2.5 用户反馈的死链处理

1. 用户可在任意卡片点「报告问题」，反馈进 `link_reports` 表；静态文件方式打开时先存在浏览器本地，用 `python app.py serve` 打开平台会自动补交，也可导出后用 `python app.py import-reports` 导入。
2. `python link_health.py`：逐条重试（HTTP → 浏览器兜底），可访问的销案。
3. 确认仍不可访问的，用 `python link_health.py --apply` 执行三件事：来源停用、同国同主题找替代链接补证、找不到替代就删除该条线索（原件留档 `curated_removed`）。
4. 所有删除与替换都写进 `removed_links` 表，可追溯、可回滚；报告中给出当次处理的链接数与结果。

## 3. 复核候选与定向检索（判断层）

### 3.1 候选复核

读 `candidates-YYYY-MM-DD.json`，逐条判断：

- 优先看 `section=tender` 且关键词落在招标公告标题/编号/截止日附近的条目；
- 只是导航、页脚、广告、语言切换造成的指纹变化 → 忽略；
- 机场扩建/航站楼翻新字样但没有行李系统范围 → 不能升级为 BHS 线索，最多记 `monitor`；
- 聚合站（TendersOnTime、TendersInfo、GlobalTenders、TendersArabia）只作发现入口，**必须**回到采购人原公告核对编号、范围、截止日；回查不到只能写"待核"。

### 3.2 定向检索（补线索）

用检索工具补充以下两类，每天各 1—2 组查询即可，不要重复昨日已入库内容：

1. 12 国机场**扩建/改造/新航站楼/航站楼翻新** 且原始资料写明行李系统（BHS / baggage handling）；
2. **明确 BHS / 旅检（HBS、EDS、CT、安检通道）招标公告**，含 CPV 34961000/34961100/38581000 或当地采购平台的对应编号。

检索词按国家 + 设备组合，覆盖英文、阿文；只采纳能打开原文、且日期在近 30 天内的条目。

### 3.3 判定门槛（与主 README 一致）

- `explicit`：原始公告/业主报告/一手供应商资料明确写出行李系统范围（规划、历史合同、已截止公告都可以算，但**不等于当前可投**）。
- `specialized`：BHS 专业厂商或专题资料；单个项目仍须回查采购人。
- `monitor`：采购门户或机场网站入口，未证实存在 BHS 招标。
- `context`：经济、局势、战略、历史资料。
- `excluded`：纯跑道、公路、停车场、无 BHS 披露的土建。

## 4. 写入数据库

### 4.1 覆盖核查结果

```bash
python app.py import daily-YYYY-MM-DD.json
```

导入前确认 `checks` 条目数 = 本轮启用资源数（脚本已保证）；输出 JSON 里的 `changed/unchanged/blocked/discovered` 计数要记入当日摘要。

### 4.2 实体线索（仅在确证后）

按 `curated-YYYY-MM-DD.json` 的 `items` 结构写文件，再执行：

```bash
python app.py curate curated-YYYY-MM-DD.json
```

字段要点：

- `kind`：`tender_notice` / `portal_update` / `project_contact` / `historical_project` / `lead_opportunity` / `video`；
- `track`：`bhs` 或 `passenger`；`country` 必须在 12 国 + 跨区域内；
- `item_key` 稳定唯一（建议 `国家-采购人-编号`），保证重复运行时幂等；
- `status=open` 的 `tender_notice` **必须**有 `details.official_notice_url` 与 `details.deadline`，且确为采购人原公告；
- 金额、供应商、联系人只写能核实的原文，缺就留空，不推断。

### 4.3 新增监测来源

只有"能按中东/12 国筛选"的招标入口才可写入 `new_resources`；只出现 BHS 关键词但无法筛国家的页面不入库。

## 5. 重建与校验

```bash
python app.py rebuild
python -m unittest discover -s . -p 'test_*.py' -v
```

`rebuild` 重建五页 HTML。测试失败 → 不提交，报告失败用例。

校验清单：

1. 五个 HTML 均存在且体积合理；
2. `daily-YYYY-MM-DD.json` 的 `checks` 去重数 = 启用资源数；
3. 无来源被误标为 `changed`（机械层不会产生 `changed`）；
4. 开放的 BHS 标数量与公告实际可投状态一致。

## 6. 更新 README 口径

改根 `README.md` 与 `airport_radar/README.md` 中的：当日日期段落（新增一段 200 字以内的当日结论）、启用/归档来源总数、`curated_items` 总数、线索进度（近两年明确 BHS / 目标 200）、开放 BHS 标数量（无则写 0）。

只改数字与当日段落，**不要**重写历史段落，不要删除既有证据说明。

## 7. 提交与推送

```bash
cd <repo>
git add -A
git commit -m "Daily sweep YYYY-MM-DD: <一句话结论>"
git push https://x-access-token:$(cat ~/.wpscomate/agent/secrets/github_token)@github.com/alexFengXW/Regional-Market-Research.git main
```

推送后**必须**把远端 URL 还原为无令牌形式，避免令牌写进 `.git/config`：

```bash
git remote set-url origin https://github.com/alexFengXW/Regional-Market-Research.git
```

推送失败（非快进）→ 先 `git pull --rebase origin main` 重试一次；仍失败则停止并报告，禁止 `push --force`。

## 8. 交付摘要（写入定时任务对话）

固定五段，中文，不超过 300 字：

1. 覆盖：启用 N 条，可读 a / 受限 b，未尝试 0；
2. 实质变化：X 条（逐条一句话）；
3. 新增线索：M 条（国家 + 采购人 + 阶段）；
4. 开放 BHS / 旅检标：数量，无则写"0，未核实到经原公告证实的开放标"；
5. 提交：commit 短哈希 + 推送状态。


## 2.10 旅检视频线索（每日 ≥5 条）

与资源库扫描分开计数，来源是厂商官网、官方 YouTube、LinkedIn 项目帖、机场与民航局账号。

```bash
python video_scan.py --plan                            # 今天轮到的国家/厂商/关键词
python video_scan.py --check videos-YYYY-MM-DD.json    # 校验：缺字段、国家不符、标题过短直接打回
python video_scan.py --import videos-YYYY-MM-DD.json   # 合格才入库（kind=video, track=passenger）
python video_scan.py --stats                           # 今天收了几条
```

红线：必须能看出机场旅检场景（安检通道、随身行李 CT/X 光、安检门、人体扫描、安检区改造）；
纯宣传片、纯渲染动画、非机场安防不收；同一条视频只收一次（按 YouTube 视频 ID 去重）；
不满 5 条就换国家、换厂商、换阿拉伯语检索词，禁止拿旧视频凑数。

---

## 2.9 页面视觉与配图规范

- **配图优先级**：原站 `og:image` / `twitter:image` / 正文首图 → 仍不合格才生成本地示意图。判定标准：宽度 ≥470px 且不是纯色块 logo。
- **示意图必须带内容**：国旗 + 国别 + 图形元素（线索=航站楼塔台、招标=文件与印章、经济=柱线与折线、过往=行李传送带），不许只放文字；文字自动缩放，禁止截断。
- **经济页以图为主**：区域概览（覆盖国家数、GDP 合计、平均增速、高风险国家数）+ GDP 横向条形 + 带国旗的国别卡 + 每条要闻配图；同一页文字段落不得连成墙。
- 国旗存放 `thumbs/flags/<iso>.png`，随仓库分发，避免离线打开时缺图。
- 缩略图与国旗只是装饰，**不写数据库、不作为证据**；证据仍以原站链接为准。

## 9. 禁止事项

- 禁止用 `seed.json` 或旧 `daily-*.json` 覆盖数据库；
- 禁止把 `blocked` 写成"无变化"；
- 禁止把聚合站条目当作已确认招标；
- 禁止编造金额、截止日、联系人；
- 禁止 `git push --force`、`git reset --hard`、删除历史文件；
- 禁止把令牌写入仓库文件、提交信息或日志。

## 2.6 「今日更新」口径

- **只收当天第一次进库的条目**：以 `curated_items.first_seen` 为准。重导入、补证据、改状态都不得
  刷新 `first_seen`，否则旧线索会连续几天霸占首页。
- 昨天及更早进库的条目自动下沉到页面底部「往日更新 · 按日归档」，按日期分组留档，不再占用今日位。
- 只收 **BHS / 旅客安检相关** 且仍在有效期内的事项：开放招标 → 在跟线索 → 当天新出现的 BHS 专项入口动态。
- 非目标（租车、食堂、保洁、发电机、培训、模拟机）即使页面很新，也**不得**进这一栏，只计入统计栏。
- 已截止的公告同样不进该栏，留在下方统计与公告列表里。
- 该栏允许少于 12 条，也允许为空；空时显示「今日无行业讯息」，禁止用无关条目凑满。

## 2.7 线索与公告的质量红线

- **状态服从截止日**：`tender_notice` 只要截止日早于今天，状态一律为已截止，不允许继续挂「候选」「开放」。导入时会自动执行 `close-expired`，手工改状态也必须以截止日为准。
- **一条标的一条记录**：同一 RFQ 被拆成 BHS / 旅检两条的，合并为一条并在备注里写明覆盖两类设备，不得出现重复卡片。
- **证据时效**：线索最近证据超过 12 个月，卡片标「证据 N 个月未更新」；这类条目不得进「今日更新」，只能作为背景或历史。
- **范围待核 ≠ 已确认**：`scope_grade` 为 monitor / aggregator_candidate 的，不得计入「已确认 BHS 项目」统计。

## 2.8 三类内容的取材口径（每条页面的今日更新各取各的）

| 页面 | 今日更新取什么 | 素材来源 |
|---|---|---|
| 线索 | 12 国内最新扩建、改造、翻新线索，含尚未披露 BHS 范围的（标注「范围待核」） | 官方业主/民航局/投资委员会网站、官方社媒账号 |
| 招标 | 新开启的招标公告与 BHS 采购入口 | 第三方聚合站（TenderOnTime/GlobalTenders 等）+ 官方招标平台，两者效力相同 |
| 经济 | 区域内各国重要新闻（经济、政局、冲突、换届、重大事件） | 官方统计与央行、国际机构、社媒；跨国事件标「跨国动态」 |

- 数量不设上限，但筛选必须严格：非本类的、过期的、范围不符的一律不进。
- 经济页每国一个专页（`country-<iso>.html`），数据存 `country_profiles`，字段缺就写「待核实」。
- 每日执行时运行 `python news_scan.py` 采集各国要闻；国别档案有变化再用 `python app.py country-import <json>` 更新（字段完整、来源可点）。

## 2.9 Cloudflare 招标站的付费代抓通道（2026-12-10 起）

本机及常见机房/移动出口都会被 TendersOnTime 判为高风险（`cf_chl_rc_ni` 挑战限流），免费中转实测全废，因此接入付费代抓作为常备通道：`airport_radar/paid_fetch.py`。

| 项 | 说明 |
|---|---|
| 供应商 | ZenRows（免费试用 1000 credits）；ScraperAPI 免费档**不含住宅代理**，会 403，别用 |
| 密钥位置 | `~/.wpscomate/agent/secrets/zenrows_key.txt`（也支持 `.txt` 后缀，永不入库） |
| 额度实测 | `js_render=true` 单独即可过 Cloudflare（约 5 credits/页）；**不要**默认挂 `premium_proxy`（贵 5 倍，且非必要） |
| 每日命令 | `python airport_radar/paid_fetch.py --provider zenrows --render --all --outdir .scratch/to-<date>` |
| 按行业抓 | 追加 `--sectors airport-tenders,material-handling-equipment-tenders,security-equipment-tenders,aviation-tenders --countries saudi-arabia,uae,...` |
| 每日额度预算 | 12 国列表 60 credits；12 国 × 3 行业 180 credits。1000 credits 约够 5～16 天，长期需升级套餐或收敛到 6 个 GCC 市场 |
| 解析口径 | 列表只有标题 + 截止日 + TOT 参考号（每页 10 条、无静态分页）；命中 `baggage/BHS/screening/x-ray/scanner` 等关键词才回源核细节 |

**判读纪律不变**：列表页只作发现入口，中标/在招一律回采购人原公告；列表未出现 BHS 不等于没项目，只能写「本通道当日未见」。

## 2.10 TendersArabia：免费的第二个招标聚合源（2026-12-10 实测）

12 家聚合站实测下来，只有 TendersOnTime 和 TendersArabia 真能给出中东可读条目，二者数据**不同源**：同批 240 条 vs 228 条标题，交集仅 2 条（0.9%），因此必须两个都跑，不能互相替代。

| 项 | 说明 |
|---|---|
| 入口 | `https://www.tendersarabia.com/tenders/<country-slug>/`，国别 slug 见脚本内 `COUNTRIES` |
| 采集 | `python airport_radar/tendersarabia_scan.py --pages 2 --out .scratch/arabia-<date>.json` |
| 成本 | 0（无 Cloudflare、无登录、无额度） |
| 单页产出 | 每国每页约 10～30 条；12 国 × 2 页 ≈ 240 条 |
| 字段 | 标题、截止日、TA 参考号、状态、摘要；**采购人详情需登录**，一律回原公告核 |
| 过滤 | 脚本内置 `baggage/luggage/BHS/conveyor/sorter/screening/x-ray/scanner/carousel/check-in` 关键词 |
| 首轮结果 | 240 条，关键词命中 0，与 TendersOnTime 结论一致 |

**其他聚合站结论**（不必再试）：TendersInfo 列表在登录墙后、GlobalTenders 是 JS 空壳（付费渲染也无内容）、TenderNews 有页面无条目、BidAssist/InstantMarkets/ConstructionWeek 直接 403、World Bank 采购 API 可用但中东 baggage 命中 0、EBRD/AIIB/UNGM 不对中东机场发标。
