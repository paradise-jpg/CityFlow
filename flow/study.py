"""Compute station-level paired comparisons. All pairs share requests and initialization."""

from . import REPORT, write
from .sim import simulate, DEFAULT, sites, run_month
import numpy as np
import csv


def study():
    totals = []
    daily = []
    for model in (1, 2):
        rows = []
        for day in range(1, 31):
            frames, s, t = simulate(dict(DEFAULT, model=model, day=day), 2)
            rows.append(s[-1])
        daily.append(np.array(rows))
        totals.append(np.array(rows).sum(axis=0))
    delta = daily[1] - daily[0]
    differences = delta[:, :, 2].sum(axis=1)
    # 7-day moving blocks preserve weekday cycles; use circular time indexing.
    rng = np.random.default_rng(1206)
    start = rng.integers(0, 30, size=(5000, 5, 1))
    idx = ((start + np.arange(7)) % 30).reshape(5000, 35)[:, :30]
    sample = differences[idx].sum(axis=1)
    out = {
        "interval": np.percentile(sample, [2.5, 97.5]).round(1).tolist(),
        "all": differences.tolist(),
        "stations": [],
    }
    for i, s in enumerate(sites):
        baseline = totals[0][i]
        r = totals[1][i]
        out["stations"].append(
            dict(
                index=i,
                id=s["id"],
                name=s["name"],
                requests=int(baseline[1]),
                meanMiss=int(baseline[2]),
                ridgeMiss=int(r[2]),
                meanFull=int(baseline[3]),
                ridgeFull=int(r[3]),
                meanMoved=int(baseline[4]),
                ridgeMoved=int(r[4]),
                gap=int(r[2] - baseline[2]),
                daily=delta[:, i, 2].tolist(),
            )
        )
    out["stations"].sort(key=lambda r: -abs(r["gap"]))
    write(REPORT / "paired.json", out)
    with (REPORT / "paired.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(out["stations"][0])[:-1], extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(out["stations"])
    print("block bootstrap", out["interval"], "days", differences.tolist())
    print([(r["name"], r["gap"]) for r in out["stations"][:8]])
    print(
        "wins ties losses",
        sum(differences < 0),
        sum(differences == 0),
        sum(differences > 0),
    )
    sensitivity = []
    for fill in [30, 40, 50, 60, 70]:
        for shock in range(3):
            for model in [1, 2]:
                m = run_month(dict(DEFAULT, model=model, shock=shock, fill=fill))
                sensitivity.append(
                    dict(fill=fill, shock=shock, model=model, **m["totals"][2])
                )
    write(REPORT / "sensitivity.json", sensitivity)
    print(
        "inventory",
        [(r["fill"], r["model"], r["miss"]) for r in sensitivity if r["shock"] == 0],
    )


if __name__ == "__main__":
    study()
