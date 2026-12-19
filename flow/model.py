"""Fit on pre-September data. At each test midnight, use only completed past days."""

import datetime as dt
from . import DATA, REPORT, read, write
import duckdb
import numpy as np

FIRST = dt.date(2024, 7, 1)
CUT = (dt.date(2025, 9, 1) - FIRST).days


def features(cube, day):
    # stack of (hour, station, direction) values
    a, b, c, d = [cube[day - i] for i in (7, 14, 21, 28)]
    weekly = (a + b + c + d) / 4
    avg = cube[day - 7 : day].mean(axis=0)
    prior = cube[day - 28 : day]
    weekend = (FIRST + dt.timedelta(days=day)).weekday() >= 5
    peer = prior[
        [((day - i + FIRST.weekday()) % 7 >= 5) == weekend for i in range(28, 0, -1)]
    ].mean(axis=0)
    near = (np.roll(weekly, 1, axis=0) + np.roll(weekly, -1, axis=0)) / 2
    out = np.stack(
        [
            np.ones_like(a),
            a,
            b,
            c,
            d,
            peer,
            avg,
            near,
            cube[day - 1],
            weekly[:, :, ::-1],
            peer[:, :, ::-1],
        ],
        axis=-1,
    )
    return out, weekly


def fit(cube):
    # two independent regressions, one per event type
    weights = []
    for side in (0, 1):
        gram = np.eye(11) * 50
        gram[0, 0] = 0
        rhs = np.zeros(11)
        for i in range(28, CUT):
            x = features(cube, i)[0][:, :, side].reshape(-1, 11)
            gram += x.T @ x
            rhs += x.T @ cube[i, :, :, side].ravel()
        weights.append(np.linalg.solve(gram, rhs))
    return weights


def build():
    stations = read(DATA / "stations.json")
    ids = {s["id"]: i for i, s in enumerate(stations)}
    db = duckdb.connect(str(DATA / "city.duckdb"), read_only=True)
    c = np.zeros((CUT + 30, 24, len(ids), 2), dtype="float64")
    for ts, s, a, b in db.execute(
        "select * from hourly where ts<'2025-10-01'"
    ).fetchall():
        c[(ts.date() - FIRST).days, ts.hour, ids[s]] = [a, b]
    w = fit(c)
    predictions = []
    for day in range(CUT, CUT + 30):
        x, week = features(c, day)
        pred = np.stack([x[:, :, k] @ w[k] for k in (0, 1)], axis=-1).clip(0)
        predictions.append([c[day - 7], week, pred])
    forecasts = np.array(predictions)
    errors = forecasts - c[CUT:, None]

    def metrics(e):
        return dict(
            mae=round(float(abs(e).mean()), 4),
            rmse=round(float(np.sqrt((e * e).mean())), 4),
        )

    score = [
        dict(
            name=name,
            **metrics(errors[:, k]),
            borrow=metrics(errors[:, k, :, :, 0]),
            returns=metrics(errors[:, k, :, :, 1]),
            daily=[metrics(v) for v in errors[:, k]],
        )
        for k, name in enumerate(["上周同小时", "四周同期均值", "岭回归"])
    ]
    print([(s["name"], s["mae"], s["rmse"]) for s in score])
    write(
        REPORT / "forecast.json",
        dict(
            models=score,
            weights=[a.tolist() for a in w],
            observations=int(c[CUT:].size),
            train_days=CUT - 28,
        ),
    )
    # Do not mix the observed hourly series into decisions.
    np.save(DATA / "forecasts.npy", forecasts)
    np.save(DATA / "observed.npy", c[CUT:])
    events = [[] for d in range(30)]
    for t, e, s, d in db.execute(
        "select t,e,src,dst from trips where t>='2025-09-01' order by t,ride_id"
    ).fetchall():
        x = t.hour * 60 + t.minute
        end = max(x + 1, e.hour * 60 + e.minute + 1440 * (e.date() - t.date()).days)
        events[t.day - 1].append([x, end, ids[s], ids[d]])
    for day, a in enumerate(events, 1):
        np.save(DATA / f"day{day:02}.npy", np.array(a, dtype="int32"))
    db.close()


if __name__ == "__main__":
    build()
