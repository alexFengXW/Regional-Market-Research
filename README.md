# Regional Market Research · 德利 BHS 资源雷达

中东 12 国机场行李处理系统（BHS）项目与市场资源台账，覆盖叙利亚、黎巴嫩、塞浦路斯、伊拉克、约旦、科威特、沙特阿拉伯、巴林、卡塔尔、阿联酋、阿曼和也门。首页总览后可分别进入**线索、招标、经济**三个页面。页眉采用提供的 CIMC|pteris 标识，三页各有独立背景与对应筛选。

| 页面 | 用途 |
| --- | --- |
| [首页](airport_radar/index.html) | 三层入口、总体数量与今日动态 |
| [线索](airport_radar/leads.html) | 有原始 BHS 证据的项目持续跟踪，按阶段、部件、国家搜索 |
| [招标](airport_radar/tenders.html) | 默认显示第三方招标信息站，可按网站、国家筛选，并分开浏览官方及国际机构采购入口 |
| [经济](airport_radar/economy.html) | 按国家、经济数据、政治局势、发展战略和历史浏览来源 |

四页是可直接打开的离线 HTML 快照；外部来源链接仍需联网。**当前没有经核实仍开放的 BHS 公告**，历史和已截止记录会明确标记。采购入口不算具体招标。黄色高亮为当日有证据的实质变化，青色表示当日新入库，与原站发布日期分别显示。

招标页已收录 32 条可筛目标国家/地区的第三方招标信息链接，来自 TendersInfo（16）、TendersOnTime（12）、GlobalTenders（2）、InstantMarkets（1）和 Iraq Business News（1）；另有 37 条政府/机场采购入口、5 条国际机构采购入口和 1 条已截止的明确 BHS 公告。第三方汇总信息用于发现线索，仍须核对采购人原公告。

截至 2026-12-06，线索页新收录达曼机场 BHS 设计、迪拜马克图姆机场 BHS 已授标、麦地那机场 T2 BHS 已授标，以及大马士革机场供应商待核信号。原站发布于 9—11 月，本次录入日不等于项目发布日期；当前仍无经核实开放的 BHS 公告。

## 本地服务和维护

Python 3.10+，无第三方依赖：

```bash
cd airport_radar
python app.py serve --port 8765
```

浏览 `http://127.0.0.1:8765/` 和 `/admin.html`。管理口令在启动终端显示。后台可维护来源的页面归属、阶段、BHS 范围、部件、摘要和核查记录；每次写入自动重建四页。每日核查规则和输入格式见 [项目说明](airport_radar/README.md) 与 [任务说明](airport_radar/DAILY_TASK_PROMPT.md)。测试命令：`python -m unittest discover -s airport_radar -p 'test_*.py' -v`。

`radar.sqlite3` 是当前台账，`seed.json` 只用于首次建库，切勿用底稿覆盖已维护数据库。当前**没有启用自动执行的每日任务**。仓库公开，请勿提交口令或受限资料；公司内网部署需接入企业认证、TLS、权限和备份。
