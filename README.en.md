# CityFlow · Bike-share rebalancing

[中文](README.md) · [Try the demo](https://paradise-jpg.github.io/CityFlow/) · [Guided tour in Chinese](https://paradise-jpg.github.io/CityFlow/#tour) · [Model notes](docs/models.md) · [Architecture and ER diagram](docs/architecture.md)

How many trucks should a bike-share operator deploy if the monthly distance budget is 11,000 km? CityFlow replays **110,712 September 2025 trips** across 83 stations in Jersey City and Hoboken. It compares three demand models, six fleet sizes and three combinations of routing and shift availability.

[![CityFlow interactive station map with simulated availability and truck movements](docs/replay.png)](https://paradise-jpg.github.io/CityFlow/)

## A practical finding

Holding all 3,789 assignments fixed, changing the distance calculation from a straight-line multiplier to a directed road network raised the estimate from **10,982.39 km to 12,330.90 km**. Twelve tasks would also exceed the 29-minute limit. Replanning with the same three trucks and four-week forecast brought the distance down to 11,832.38 km, still above budget.

Each row below is the best feasible September candidate in its mode, minimizing missed rentals plus half the number of initially blocked returns.

| Routing and shift | Trucks | Forecast | Truck-hours available | Distance (km) | Missed rentals | Blocked returns |
|---|---:|---|---:|---:|---:|---:|
| Directed roads, all day | 2 | Ridge | 1,440 | 8,319.81 | 1,035 | 2,844 |
| Directed roads, two peaks | 6 | Four-week mean | 1,440 | 8,612.46 | 546 | 1,788 |

Peak availability runs from 06:00 to 10:00 and 16:00 to 20:00. The comparison changes fleet size, timing and forecasting method together. It does not isolate the effect of shift timing or account for vehicle acquisition and staffing costs. [All 54 scenarios](reports/road_study.csv) · [October retrospective check](reports/road_study.json)

[Route comparison screenshot](docs/roads.png) · [Forecast comparison screenshot](docs/forecast.png)

## Explore without installing anything

The web interface is in Chinese. Open **城市回放** (replay) at 08:30 on September 18, select Grove St PATH and switch between the three controls above the map. The default scenario gives 43, 24 and 10 blocked returns at that station with no dispatch, inventory-driven dispatch and predictive dispatch respectively. Open **路网与排班** (routes and shifts) and drag the monthly distance slider to 8,250 km to see how the selected fleet changes.

The [standalone browser file](docs/index.html) contains precomputed results for 270 day/model/mode combinations and nine monthly summaries. Download the raw file and open it with a modern browser such as Chrome or Edge. Live recomputation, database writes and detailed exports require the local application.

## Reproduce the work

For a fresh Windows x64 checkout, install Python 3.12, the Visual Studio C build tools and Node.js 24. Run `rebuild.cmd` from the repository root to fetch the data, compile C, run experiments, build the UI and execute the full tests. Use `只读模式.cmd` for read-only operation. For experiment storage, set `CITYFLOW_MYSQL` to the MySQL 8.0 server executable and run `启动 CityFlow.cmd`. The server listens on localhost port 18970. Use `停止 CityFlow.cmd` to shut it down. [Full build notes](docs/工程说明.md)

| Component | Implementation |
|---|---|
| Station selection and hourly demand | [DuckDB SQL](sql/clean.sql) · [Python](flow/prepare.py) |
| Forecasts and time split | [Ridge and seasonal baselines](flow/model.py) |
| Truck routing | [Turn-aware Dijkstra](flow/street.py) |
| Event simulation and assignment | [C engine](native/replay.c) · [Python interface](flow/sim.py) |
| Experiment records | [MySQL schema](sql/schema.sql) · [Window query](sql/compare.sql) |
| Evaluation | [Paired analysis](flow/study.py) · [Holdout](flow/holdout.py) · [Road scenarios](flow/road_study.py) |

GitHub Actions verifies the public archive, tests the assignment solver against exhaustive enumeration, builds the Vue app and exercises it in Chromium. The full local suite adds event reconciliation, API and network tests.

## Scope and attribution

The 15-month sample includes 1,239,592 cleaned historical rides. October adds 98,879 rides. Completed rides serve as demand proxies. Capacities, initial inventory and operational outcomes are simulated. The directed-road analysis was added after the original October evaluation. No actual lost revenue, unmet demand or real-time road conditions are inferred.

Noncommercial, AI-assisted research project. No affiliation with the bike-share operator. [Trip data](https://citibikenyc.com/system-data) · [Usage terms](https://citibikenyc.com/data-sharing-policy) · [US Census TIGER/Line](https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.2024.html) · [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Geofabrik](https://download.geofabrik.de/north-america/us/new-jersey.html). The derived road database can be exported from the routes page under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). [Third-party notices](THIRD_PARTY.txt).
