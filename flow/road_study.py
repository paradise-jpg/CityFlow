"""Retrospective sensitivity to road geometry and vehicle availability."""

import csv
from . import REPORT, read, write
from .sim import simulate, DEFAULT, streets
from .holdout import evaluate


def recost():
    cost = streets()
    old = new = bad = tasks = 0
    for day in range(1, 31):
        _, _, jobs = simulate(dict(DEFAULT, day=day, model=1), 2)
        for row in jobs.tolist():
            _, _, base, u, v, *_, length = row
            x = int(cost[base, u])
            y = int(cost[u, v])
            new += x + y
            old += length
            tasks += 1
            bad += (x + 349) // 350 + (y + 349) // 350 + 6 > 29
    return dict(
        legacy=round(old / 1000, 2), km=round(new / 1000, 2), late=bad, tasks=tasks
    )


def run():
    protocol = read(REPORT / "protocol.json")
    budget = protocol["monthly_km_budget_september"]
    rows = []
    winners = []
    for routing in (0, 1, 2):
        for model in range(3):
            for trucks in range(1, 7):
                miss = blocked = length = tasks = moved = 0
                for day in range(1, 31):
                    f, _, t = simulate(
                        dict(
                            DEFAULT,
                            day=day,
                            model=model,
                            trucks=trucks,
                            routing=routing,
                        ),
                        2,
                    )
                    last = f[-1].tolist()
                    miss += last[2]
                    blocked += last[3]
                    length += last[8]
                    moved += last[7]
                    tasks += len(t)
                rows.append(
                    dict(
                        routing=routing,
                        model=model,
                        trucks=trucks,
                        miss=miss,
                        blocked=blocked,
                        km=length / 1000,
                        tasks=tasks,
                        moved=moved,
                        hours=trucks * (8 if routing == 2 else 24) * 30,
                        score=miss + protocol["weight_blocked"] * blocked,
                        within=length <= 1000 * budget,
                    )
                )
        winner = min(
            (r for r in rows if r["routing"] == routing and r["within"]),
            key=lambda r: (r["score"], r["km"]),
        )
        winners.append(winner)
        print("winner", winner, flush=True)
    assert all(winners[0][k] == v for k, v in protocol["selected_on_september"].items())
    old = recost()
    print("recost", old, flush=True)
    checks = []
    for mode, row in enumerate(winners):
        report = evaluate(mode, row) if mode else read(REPORT / "holdout.json")
        assert (
            report["source"]["sha256"]
            == read(REPORT / "holdout.json")["source"]["sha256"]
        )
        checks.append(report["rows"][report["choice"]])
    print("October", checks)
    write(
        REPORT / "road_study.json",
        dict(rows=rows, winners=winners, recost=old, checks=checks, budget=budget),
    )
    with (REPORT / "road_study.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    run()
