# 从一次借车到一条实验记录

[项目首页](../README.md) · [English overview](../README.en.md) · [复现环境与接口](工程说明.md) · [算法](models.md)

## 数据怎么走

```mermaid
flowchart LR
  subgraph input["离线准备"]
    rides["公开骑行月报"] --> clean["DuckDB 清洗与站点筛选"]
    clean --> lag["逐站每小时借还量"]
    clean --> ev["分钟事件流"]
    osm["OSM 道路与转向"] --> path["有向最短路径"]
    lag --> pred["同期均值与岭回归"]
  end
  subgraph sim["回放与实验"]
    ev --> c["C 库存仿真与调车分配"]
    pred --> c
    path --> c
    c --> out["快照、任务、月度结果"]
  end
  out --> api["FastAPI 本机服务"]
  api --> web["Vue 交互工作台"]
  api --> db[("MySQL 实验档案")]
  out --> bundle["预计算与压缩"]
  bundle --> pages["GitHub Pages 只读演示"]
```

公开演示读取浏览器中的压缩数据。回放、路径切换和预算比较在浏览器内完成。只有完整版能实时修改车队、库存和压力参数，写入实验档案，或按需查询 DuckDB。底图的道路与水面来自 TIGER/Line，行车路线使用另一组 OSM 路网数据。

| 示例 | 输入与输出 | 实现 |
|---|---|---|
| 站点 JC115 的借还量 | 骑行起点和终点分开按小时计数，包含零值 | [清洗 SQL](../sql/clean.sql) |
| 08 点的库存目标 | 过去完整日期的特征 → 未来一小时净借车量 | [预测](../flow/model.py) · [时间切片](../flow/sim.py) |
| 08:00 派单 | 车辆位置、站点库存、路网距离 → 装卸计划 | [C 引擎](../native/replay.c) |
| 08:30 地图 | 覆盖截至 08:29 的事件，点击站点联动单站详情 | [地图](../web/src/Map.vue) |
| 保存与复算 | 原参数、引擎版本、三套结果在同一事务中写入 | [持久化](../flow/store.py) · [去重查询](../sql/compare.sql) |

## MySQL 实体关系

```mermaid
erDiagram
  experiments ||--|{ outcomes : evaluates
  outcomes ||--|{ station_outcomes : summarizes
  outcomes ||--o{ transfers : dispatches
  experiments {
    bigint id PK
    datetime created_at
    varchar label
    json scenario
    char signature
    varchar engine_version
  }
  outcomes {
    bigint experiment PK,FK
    smallint policy PK
    int requests
    int miss
    int blocked
    int meters
    int delivered
  }
  station_outcomes {
    bigint experiment PK,FK
    smallint policy PK,FK
    varchar station PK
    int final_stock
    int requests
    int miss
    int blocked
    int delivered
    int collected
    int waiting
  }
  transfers {
    bigint experiment PK,FK
    smallint policy PK,FK
    int seq PK
    int start_min
    int truck
    varchar origin
    varchar pickup
    varchar destination
    int pickup_min
    int delivery_min
    int planned
    int loaded
    int unloaded
    int meters
  }
```

一次保存写入 1 条实验、3 条策略结果、249 条逐站结果和数量可变的任务。策略编号 0、1、2 分别代表无调度、库存响应和预测调度。无调度不会有任务。任务号只在同一实验和同一策略下唯一，因此主键包含三个字段。

[建表 SQL](../sql/schema.sql) 用复合外键保证任务和站点行属于同一个策略。重跑同一配置时保留原记录。[分析查询](../sql/compare.sql) 依据参数与引擎版本组成的签名分组，用窗口函数保留每组最新一条，再比较两种有车策略，避免重复保存改变站点排名。数据版本发生变动也需要更新引擎版本。

## What runs where

Historical files are normalized into an event stream and hourly station series. Forecasts and a directed distance matrix feed the C replay engine. The local API can store one experiment with three policy outcomes and 249 station rows atomically. GitHub Pages only receives a static, precomputed export, with no connection to the local database.
