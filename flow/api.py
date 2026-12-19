import io
import csv
import json
from . import ROOT, DATA
from .sim import results, run_month, sites, DIST, streets
from .analytics import config, od
from .store import Store
from fastapi import FastAPI, HTTPException, Request, Query
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal

app = FastAPI(
    title="CityFlow · 城市单车供需实验台",
    version="0.2.0",
    docs_url=None,
    redoc_url=None,
)
store = Store()
app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=3)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST" and (
        request.headers.get("sec-fetch-site") == "cross-site"
        or request.headers.get("origin", "http://127.0.0.1:18970")
        not in (
            "http://localhost:18970",
            "http://127.0.0.1:18970",
            "http://localhost:5173",
        )
    ):
        return Response(status_code=403)
    if int(request.headers.get("content-length", "0")) > 8192:
        return Response(status_code=413)
    result = await call_next(request)
    result.headers["X-Content-Type-Options"] = "nosniff"
    result.headers["X-Frame-Options"] = "DENY"
    return result


class Scenario(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    day: int = Field(ge=1, le=30)
    trucks: int = Field(ge=1, le=6)
    limit: int = Field(ge=4, le=20)
    fill: int = Field(ge=25, le=75)
    model: int = Field(ge=0, le=2)
    shock: int = Field(ge=0, le=2)
    routing: int = Field(ge=0, le=2, default=0)


class Save(BaseModel):
    config: Scenario
    label: str = Field(min_length=1, max_length=80)


@app.get("/api/config")
def load():
    return {**config(), "database": "MySQL" if store.client else "只读"}


@app.get("/api/map")
def geo():
    return FileResponse(DATA / "map.json")


@app.get("/api/streets")
def street_asset():
    return FileResponse(DATA / "streets.json", media_type="application/json")


@app.get("/showcase")
def showcase():
    return FileResponse(ROOT / "CityFlow-作品演示.html", media_type="text/html")


@app.get("/api/od")
def matrix(day: int = Query(0, ge=0, le=30)):
    return od(day)


@app.post("/api/run")
def run(data: Scenario):
    return Response(
        json.dumps(results(data.model_dump()), separators=(",", ":")),
        media_type="application/json",
    )


@app.post("/api/month")
def month(data: Scenario):
    return run_month(data.model_dump())


@app.get("/api/history")
def history():
    return (
        dict(runs=store.history(), diffs=store.diffs())
        if store.client
        else dict(runs=[], diffs=[])
    )


@app.post("/api/save")
def save(payload: Save):
    if not store.client:
        raise HTTPException(409, "当前为只读模式")
    if not payload.label.strip():
        raise HTTPException(422, "实验名称不能为空")
    return dict(
        id=store.save(payload.label.strip(), results(payload.config.model_dump()))
    )


@app.post("/api/export/{kind}")
def export(kind: Literal["tasks", "stations", "month"], payload: Scenario):
    cfg = payload.model_dump()
    buf = io.StringIO()
    w = csv.writer(buf)
    if kind == "month":
        w.writerow(
            ["9 月日期", "策略", "请求", "无车", "满桩", "调度里程 km", "成功调入"]
        )
        for day, row in enumerate(run_month(cfg)["days"], 1):
            for k, v in enumerate(row):
                w.writerow(
                    [
                        day,
                        ["无调度", "库存响应", "预测调度"][k],
                        v["requests"],
                        v["miss"],
                        v["blocked"],
                        v["km"],
                        v["moved"],
                    ]
                )
    else:
        policies = results(cfg)["policies"]
        if kind == "tasks":
            matrix = streets() if cfg["routing"] else DIST
            w.writerow(
                [
                    "策略",
                    "派单分钟",
                    "车辆",
                    "出发站",
                    "调出站",
                    "调入站",
                    "装车分钟",
                    "卸车分钟",
                    "计划量",
                    "实装",
                    "实卸",
                    "米",
                    "到调出站米",
                    "装卸段米",
                    "距离与班次",
                ]
            )
            for k, r in enumerate(policies):
                for t in r["jobs"]:
                    w.writerow(
                        [
                            ["无调度", "库存响应", "预测调度"][k],
                            t[0],
                            t[1] + 1,
                            *(sites[x]["id"] for x in t[2:5]),
                            *t[5:],
                            matrix[t[2], t[3]],
                            matrix[t[3], t[4]],
                            ["系数估算", "路网全天", "路网双峰"][cfg["routing"]],
                        ]
                    )
        else:
            w.writerow(
                [
                    "策略",
                    "站点",
                    "库存",
                    "借车请求",
                    "无车",
                    "满桩",
                    "调入",
                    "调出",
                    "排队还车",
                ]
            )
            for k, r in enumerate(policies):
                for s, row in zip(sites, r["sites"][-1]):
                    w.writerow([["无调度", "库存响应", "预测调度"][k], s["id"], *row])
    return Response(
        buf.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="cityflow-{kind}.csv"'},
    )


if (ROOT / "web/dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="ui")
