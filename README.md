# Regional Market Research · 中东 12 国 BHS 资源雷达

这是一个面向机场行李处理系统（BHS）的资源收集与跟踪原型，覆盖叙利亚、黎巴嫩、塞浦路斯、伊拉克、约旦、科威特、沙特、巴林、卡塔尔、阿联酋、阿曼和也门。它把**明确涉及 BHS 的项目**、专业来源、招标监测入口及市场背景分层展示，并提供中英阿关键词搜索、部件筛选、每日变化记录和本地维护后台。

## 快速使用

- [打开离线首页](airport_radar/index.html)：无需启动服务，查看当前数据快照及原始来源链接。
- 启动本地服务和维护后台（Python 3.10+，无需第三方依赖）：

  ```bash
  cd airport_radar
  python app.py serve --port 8765
  ```

  浏览 `http://127.0.0.1:8765/` 和 `http://127.0.0.1:8765/admin.html`。管理口令在首次启动的终端显示，仅供本机使用。
- 运行核查规则测试：`python -m unittest discover -s airport_radar -p 'test_*.py' -v`（从仓库根目录执行）。

## 数据口径

默认 BHS 视图包含已证实范围的项目、BHS 专业来源和可检索的招标入口。单独的跑道、公路、普通土建等项目已归档；未写明行李系统范围的机场扩建仅作为市场背景。`明确 BHS 范围` 不等于当前开放招标：历史授标、规划和已截止采购均在摘要中标明。

现有 `radar.sqlite3` 为可继续维护的数据库，`seed.json` 只用于首次建库；不要用底稿覆盖已有数据库。黄色高亮表示今日录入并有证据的实质变化，青色表示今日新入库的来源。访问受限或未核查不等于没有更新。日期使用北京时间。

## 项目文件

| 路径 | 用途 |
| --- | --- |
| [`airport_radar/README.md`](airport_radar/README.md) | 完整使用说明、BHS 分类与部署边界 |
| [`airport_radar/index.html`](airport_radar/index.html) | 自包含离线首页快照 |
| [`airport_radar/admin.html`](airport_radar/admin.html) | 本地维护页面 |
| [`airport_radar/app.py`](airport_radar/app.py) | 本地 HTTP 接口及首页重建 |
| [`airport_radar/storage.py`](airport_radar/storage.py) | SQLite 存储、核查导入和去重 |
| [`airport_radar/bhs_taxonomy.py`](airport_radar/bhs_taxonomy.py) | BHS 分类与多语关键词 |
| [`airport_radar/radar.sqlite3`](airport_radar/radar.sqlite3) | 当前数据库快照 |
| [`airport_radar/seed.json`](airport_radar/seed.json) | 首次建库底稿 |
| [`airport_radar/DAILY_TASK_PROMPT.md`](airport_radar/DAILY_TASK_PROMPT.md) | 后续定时研究任务的执行要求 |

仓库还包含页面模板、Logo、每日导入示例及测试。**每日自动更新尚未启用**；设置定时任务时应读取并写回最新版数据库和 HTML。仓库为公开仓库，不要提交本机口令、登录凭证或受限招标文件。正式内网部署需要公司身份认证、TLS、权限与备份。
