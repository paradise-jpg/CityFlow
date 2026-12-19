"""Evaluate the preregistered September decision on fresh October files."""

from . import DATA, REPORT, ROOT, read, write
import hashlib
import zipfile
import shutil
import subprocess
import numpy as np
import duckdb
from .sim import sites, N, engine, DEFAULT
from .model import FIRST, features, CUT

NAME = "JC-202510-citibike-tripdata.zip"
URL = "https://s3.amazonaws.com/tripdata/" + NAME


def evaluate(routing=0, selected=None):
    protocol = read(REPORT / "protocol.json")
    weight = protocol["weight_blocked"]
    choice = min(
        (
            row
            for row in read(REPORT / "sweep.json")
            if row["km"] <= protocol["monthly_km_budget_september"]
        ),
        key=lambda x: (x["miss"] + weight * x["blocked"], x["km"]),
    )
    assert all(choice[k] == v for k, v in protocol["selected_on_september"].items())
    if routing:
        choice = selected
    archive = DATA / "raw" / NAME
    if not archive.exists():
        subprocess.run(
            [
                "curl.exe",
                "-fLsS",
                "--max-time",
                "90",
                "--retry",
                "2",
                URL,
                "-o",
                str(archive),
            ],
            check=True,
        )
    temp = DATA / "october.csv"
    with zipfile.ZipFile(archive) as z:
        with z.open(NAME[:-4] + ".csv") as src, temp.open("wb") as f:
            shutil.copyfileobj(src, f)
    # Keep exactly the base cleaning predicates; never re-select stations on test data.
    clean = (
        (ROOT / "sql/clean.sql")
        .read_text(encoding="utf8")
        .split("CREATE OR REPLACE TABLE stations")[0]
    )
    clean = (
        clean.replace("data/stage/*.csv", temp.as_posix().replace("'", "''"))
        .replace("2025-10-01", "2025-11-01")
        .replace("2024-07-01", "2025-10-01")
    )
    ids = {s["id"]: i for i, s in enumerate(sites)}
    start = CUT + 30
    cube = np.zeros((start + 31, 24, N, 2))
    groups = [[] for _ in range(31)]
    with duckdb.connect(str(DATA / "city.duckdb"), read_only=True) as db:
        for ts, s, a, b in db.execute(
            "SELECT * FROM hourly WHERE ts>='2025-09-01'"
        ).fetchall():
            cube[(ts.date() - FIRST).days, ts.hour, ids[s]] = [a, b]
    with duckdb.connect() as db:
        db.execute(clean)
        raw = db.execute("select count(*) from tagged").fetchone()[0]
        for t, e, u, v in db.execute(
            "select t,e,src,dst from tagged where verdict='ok' order by t,ride_id"
        ).fetchall():
            if u not in ids or v not in ids:
                continue
            x = t.hour * 60 + t.minute
            y = max(x + 1, e.hour * 60 + e.minute + 1440 * (e.date() - t.date()).days)
            groups[t.day - 1].append([x, y, ids[u], ids[v]])
            cube[start + t.day - 1, t.hour, ids[u], 0] += 1
            if e.month == 10:
                cube[start + e.day - 1, e.hour, ids[v], 1] += 1
    temp.unlink()
    weights = np.array(read(REPORT / "forecast.json")["weights"])
    raw_scores = []
    preds = []
    for day in range(31):
        ix = start + day
        design, week = features(cube, ix)
        ridge = np.stack(
            [design[:, :, i] @ weights[i] for i in range(2)], axis=-1
        ).clip(0)
        forecast = np.array([cube[ix - 7], week, ridge])
        preds.append(forecast)
        scores = []
        for mode, model in [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]:
            frame, _, _ = engine(
                dict(
                    DEFAULT,
                    routing=routing,
                    trucks=choice["trucks"],
                    limit=protocol["truck_capacity"],
                    fill=protocol["inventory_percent"],
                ),
                mode,
                np.array(groups[day], dtype=np.int32),
                forecast[model],
            )
            scores.append(frame[-1])
        raw_scores.append(scores)
    totals = np.array(raw_scores).sum(axis=0)
    mae = abs(np.array(preds) - cube[start:, None]).mean(axis=(0, 2, 3, 4))
    budget = protocol["fixed_daily_equivalent_km"] * 31
    rows = [
        dict(
            name=name,
            miss=int(v[2]),
            blocked=int(v[3]),
            km=round(v[8] / 1000, 2),
            score=float(v[2] + weight * v[3]),
            within=bool(v[8] / 1000 <= budget),
            mae=None if i < 2 else round(float(mae[i - 2]), 4),
        )
        for i, (name, v) in enumerate(
            zip(["无调度", "库存响应", "上周同小时", "四周同期均值", "岭回归"], totals)
        )
    ]
    assert len(set(totals[:, 1])) == 1 and all(groups)
    report = dict(
        raw=raw,
        rides=int(totals[0, 1]),
        budget=round(budget, 2),
        choice=choice["model"] + 2,
        rows=rows,
        source=dict(
            file=NAME,
            url=URL,
            bytes=archive.stat().st_size,
            sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
        ),
        protocol=hashlib.sha256(
            (REPORT / "protocol.json").read_text(encoding="utf8").encode()
        ).hexdigest(),
    )
    if routing:
        return report
    print(report)
    write(REPORT / "holdout.json", report)


if __name__ == "__main__":
    evaluate()
