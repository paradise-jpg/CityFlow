# CityFlow · 城市单车供需实验台

**在给定调度里程预算下，应使用多大车队和哪一种预测模型？** 本项目把历史订单清洗、逐站预测、分钟级库存模拟、派车分配和跨月验证放进同一套可复查的实验流程。研究区域是美国新泽西州泽西市及霍博肯。当前版本为本地研究原型 v0.2.0，所有库存和运营收益均为模拟值。

[在线演示](https://paradise-jpg.github.io/CityFlow/) · [八步导览](https://paradise-jpg.github.io/CityFlow/#tour)

## 本机打开

首次从源码运行请先阅读 [环境要求](docs/工程说明.md) 并执行 rebuild.cmd。构建完成后双击 **启动 CityFlow.cmd**，浏览器访问 [本地工作台](http://127.0.0.1:18970/)。若已启动，再次运行只会打开页面。双击 **停止 CityFlow.cmd** 正常关闭 Web 和独立 MySQL 实例，等待约 5 秒。只读模式可在不启用 MySQL 的情况下使用仿真、分析、导出功能，先停主服务再双击 **只读模式.cmd**。

**给面试官演示** 可单独复制 CityFlow-作品演示.html，在支持 DecompressionStream 的现代 Edge 或 Chrome 中打开。该文件内置 30 天 × 3 模型 × 3 种距离与排班设置的日回放、三种策略、月度结果、站点差异、预算筛选与十月验证。体积约 13.6 MB。它使用预计算结果，不能使用本机 MySQL、实时改车队或导出。文件中没有逐笔原始订单、账号或实验档案。聊天软件内置预览可能禁用脚本，可下载后在浏览器中打开。

## 面试开场可以直接演示的问题

**把直线估算换成有方向的道路后，原方案还能守住里程预算吗？** 点「路网与排班」，交换起点和终点。Grove St PATH 到 City Hall 的模拟路线为 572 米，返回为 186 米。再核对整月的 3,789 个任务，旧方案的预计里程从 10,982.39 km 升到 12,330.90 km，另有 12 单超时。

拖动预算和车队上限，查看 54 个候选中各模式的可行选择。点击「复算」可将选定方案带入全月对照。按原预算运行，双峰班次要同时拥有 6 辆车，全天方案只需 2 辆。两者可用车时相同，购置和人员成本仍须另行评估。[路网对照报告](docs/路网与排班.md) 提供计算过程、跨月复核和局限。

## 建议体验顺序

1. 城市回放。选择 9 月 18 日，在 08:30 切换三种策略，点站点或异常排行，再把时间轴拖到全天末尾。主指标随时间变化，底部表格始终是全日结果。
2. 供需分析。用站点代码 JC115 搜索，查看起终点、订单量、中位时长、会员和电助力车占比所需的分子。
3. 需求预测。对比模型 MAE 和下游拒借次数。输入日期控制逐站曲线，全月表格保持固定。
4. 调度任务。按站点过滤，点某次调车返回卸车所在时段。调度车未卸完时会保留余车，下一次实际卸车量可能高于当次装车量。
5. 策略实验。首段根据当前参数回放 30 天。预算选择器基于另一个固定的 18 组实验网格，不会使用自定义库存值。选择车辆上限、里程和满桩权重，检查十月结果，再找预测调度退步的站点。
6. 实验档案。保存方案时，MySQL 在一个事务内写入当日场景、三组结果、249 条逐站记录和任务。可查看最近 100 条并复算。逐站差异按全部不同参数组合去重汇总。
7. 数据与方法。核对数据清洗、模型假设和源文件摘要。移动端从左上角菜单打开各页。

[研究结果与局限](docs/实验报告.md) · [架构、数据库和复现步骤](docs/工程说明.md) · [分步导览](https://paradise-jpg.github.io/CityFlow/#tour)

## 代码入口

| 入口 | 职责 |
|---|---|
| scripts/fetch.py、sql/clean.sql、flow/prepare.py | 公开压缩包、哈希校验、DuckDB 清洗、Parquet、离线底图 |
| flow/street.py、flow/road_study.py | 单行和转向规则、最短路、旧派单复核、车队班次与跨月实验 |
| flow/model.py | 同期基线、岭回归、按完整日期隔离拟合和测试 |
| native/replay.c、flow/sim.py | 分钟事件、库存守恒、候选任务与动态规划、批量对照 |
| flow/study.py、flow/holdout.py | 站点分解、循环分块重采样、库存敏感性、时间外验证 |
| flow/store.py、sql/schema.sql、sql/compare.sql | MySQL 专用实例、参数化事务、去重与站点贡献查询 |
| flow/api.py、serve.py | FastAPI、请求校验、本地静态网页、只读模式 |
| web/src | Vue 3、TypeScript、Canvas 地图、SVG 图表 |
| tests | Python 独立核算、C 穷举分配对照、接口测试 |

## 数据、引用与贡献说明

- [官方骑行数据入口](https://citibikenyc.com/system-data) 与 [数据使用条款](https://citibikenyc.com/data-sharing-policy)。公开记录来自运营方，未提供真实未完成需求。作品用于非商业学习和研究，与运营方无隶属或赞助关系，未将原始数据作为独立数据集再分发。
- 行车路线基于 [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) 的 [Geofabrik 新泽西州历史数据](https://download.geofabrik.de/north-america/us/new-jersey.html)。派生道路数据按 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供，可在路网页导出。
- 底图采用美国人口普查局 [TIGER/Line 2024](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.2024.html) 的 Hudson County 道路及水域矢量。下载地址、文件大小和摘要见 reports/sources.json，10 月来源见 reports/holdout.json。
- 场景参考 [Microsoft MARO 的单车再平衡问题说明](https://github.com/microsoft/maro/blob/master/docs/source/scenarios/citi_bike.rst)，本项目独立实现仿真与分派。Vue 与 Lucide 的前端声明见 THIRD_PARTY.txt。
- 本研究项目使用 AI 辅助编程与撰写，结论可通过代码、报告及测试复核。
