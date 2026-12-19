# CityFlow · 共享单车调度实验台

[![构建、算法与浏览器检查](https://github.com/paradise-jpg/CityFlow/actions/workflows/check.yml/badge.svg)](https://github.com/paradise-jpg/CityFlow/actions/workflows/check.yml)　**[打开在线演示](https://paradise-jpg.github.io/CityFlow/)**　·　[八步导览](https://paradise-jpg.github.io/CityFlow/#tour)　·　[English](README.en.md)

早高峰，一边的站点停满了车，另一边的乘客却借不到车。**如果调度车每月最多跑 11,000 公里，应该派几辆车，什么时候派？**

CityFlow 用美国泽西市与霍博肯的历史骑行记录，逐分钟模拟单车借还和货车调运。在 83 个站点上对比 3 种预测模型、6 档车队规模和 3 种路程与排班设置。可查看每次派单、复查站点库存，也可以修改预算重新筛选 54 个方案。

[![9 月 18 日早上 8 点半的模拟地图。右侧为 Grove St PATH 的库存与逐小时预测](docs/replay.png)](https://paradise-jpg.github.io/CityFlow/#tour)

## 一分钟看懂调度

1. **看一个站。** 打开[导览](https://paradise-jpg.github.io/CityFlow/#tour)，保留默认的 9 月 18 日 08:30 和 Grove St PATH。切换地图上方的三种策略。该站都停满了 39 辆车，累计还车受阻却分别为 **43、24、10 次**。同样的当前库存，乘客经历可能不同。
2. **追一笔任务。** 在「调度任务」选择预测调度，搜索 `JC115`。08:00 的 1 号车从该站搬走 10 辆单车，08:22 在 Marin Light Rail 卸车。点「查路线」核对两站之间的道路。
3. **做一次取舍。** 进入「路网与排班」，保留最多 6 辆车。把月预算从 11,000 降到 8,500 公里，再降到 8,250 公里。双峰模式先更换预测模型，再把车队从 6 辆缩到 5 辆。

## 最影响决策的两个发现

**原计划只剩 17.61 公里余量。** 固定 3,789 个任务不动，按单行道和转向限制逐段复核，9 月总里程从 10,982.39 上升到 12,330.90 公里，12 单超过 29 分钟。即使保留三辆车、用同一模型重新派单，仍要跑 11,832.38 公里。

**预测更准也可能让更多人借不到车。** 在三车、全天、系数估算的基准中，岭回归平均绝对误差为 1.0971，优于四周均值的 1.1543，模拟拒借却多出 48 次。按天分块重采样的差异区间跨过零，单月结果不足以证明某个模型始终更好。

| 9 月路网方案 | 预测模型 | 可用车时 | 里程 km | 模拟拒借 | 模拟满桩 |
|---|---|---:|---:|---:|---:|
| 2 辆全天 | 岭回归 | 1,440 | 8,319.81 | 1,035 | 2,844 |
| 6 辆双峰 | 四周同期均值 | 1,440 | 8,612.46 | 546 | 1,788 |

两行分别是各模式预算内「拒借 + 0.5 × 满桩」最低的候选。双峰指 06–10 时和 16–20 时。两组的车辆数、模型和排班同时改变，不能把全部差异归因于排班。购车与用工成本未计入。

[路网与跨月复查](docs/路网与排班.md) · [预测误差与稳健性](docs/实验报告.md) · [54 组候选 CSV](reports/road_study.csv) · [6,806 条站间里程 CSV](reports/network.csv)

<details>
<summary>展开查看站间路线和需求预测截图</summary>

![同一对站点的两个方向分别为 572 米和 186 米](docs/roads.png)

![三种模型的全月误差及单站预测](docs/forecast.png)

</details>

## 技术实现

[系统架构与 MySQL 实体关系图](docs/architecture.md) · [数学推导与医院站案例](docs/models.md) · [构建、接口与复现步骤](docs/工程说明.md)

| 模块 | 实现与边界 |
|---|---|
| [数据清洗](sql/clean.sql) | DuckDB 处理 15 个月的 1,366,187 条骑行，保留 1,239,592 条，按测试期前的活跃度固定站点 |
| [需求预测](flow/model.py) | NumPy 按借、还分别拟合岭回归，和上周同小时、四周同期均值对比。每天只用此前已完成日期 |
| [路网](flow/street.py) | 用到达路口时的驶入方向扩展 Dijkstra 状态，支持部分禁止转向和指定转向 |
| [分钟事件引擎](native/replay.c) | C 实现库存守恒、满桩重试、车辆载货和派单。先贪心生成候选，再用状态压缩动态规划分配车辆 |
| [实验档案](flow/store.py) | MySQL 事务保存三种策略及 249 条逐站结果，[窗口查询](sql/compare.sql)按参数去重 |
| [交互工作台](web/src) | Vue 3、TypeScript、Canvas 与 FastAPI。地图、时间轴和站点选择联动 |
| [测试](.github/workflows/check.yml) | 云端核对 1,000 组 C 分配与穷举解、演示数据、前端构建、桌面和窄屏交互。本机完整数据测试另含逐分钟复核 |

## 运行方式

- **直接体验**　[打开网页](https://paradise-jpg.github.io/CityFlow/)，无需登录。也可下载 [docs/index.html](https://github.com/paradise-jpg/CityFlow/raw/refs/heads/main/docs/index.html) 并用现代 Edge 或 Chrome 打开。约 13.6 MB，内置 270 组日回放和 9 组月度汇总。线上预算滑块筛选已计算方案。
- **本机复算**　Windows x64 下安装 Python 3.12、Visual Studio C 编译工具和 Node.js 24。在新克隆的项目根目录运行 `rebuild.cmd` 获取公开数据、编译、建模并测试。完成后双击 `只读模式.cmd` 即可改变库存、车数和需求情景并导出 CSV。
- **保存实验**　将 `CITYFLOW_MYSQL` 指向 MySQL 8.0 的 `mysqld.exe` 后运行 `启动 CityFlow.cmd`。项目使用独立的数据目录，仅监听本机。退出时运行 `停止 CityFlow.cmd`。请先阅读[工程说明](docs/工程说明.md)。

## 数据边界与引用

2025 年 9 月的 110,712 条骑行用于策略比较，10 月另取 98,879 条骑行复查。来源只记录已完成骑行。站容、初始库存、拒借、满桩和运营里程属于模拟设定或输出。原始记录、数据库实例、登录凭据和个人实验档案不随仓库提供。路网实验在查看十月基准结果后追加。

- [官方骑行数据入口](https://citibikenyc.com/system-data) 与 [数据使用条款](https://citibikenyc.com/data-sharing-policy)。公开记录来自运营方，未提供真实未完成需求。作品用于非商业学习和研究，与运营方无隶属或赞助关系，未将原始数据作为独立数据集再分发。
- 行车路线基于 [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) 的 [Geofabrik 新泽西州历史数据](https://download.geofabrik.de/north-america/us/new-jersey.html)。派生道路数据按 [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) 提供，可在路网页导出。
- 底图采用美国人口普查局 [TIGER/Line 2024](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.2024.html) 的 Hudson County 道路及水域矢量。下载地址、文件大小和摘要见 reports/sources.json，10 月来源见 reports/holdout.json。
- 场景参考 [Microsoft MARO 的单车再平衡问题说明](https://github.com/microsoft/maro/blob/master/docs/source/scenarios/citi_bike.rst)，本项目独立实现仿真与分派。Vue 与 Lucide 的前端声明见 THIRD_PARTY.txt。
- 本研究项目使用 AI 辅助编程与撰写，结论可通过代码、报告及测试复核。
