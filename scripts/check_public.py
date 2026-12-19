"""Standard-library release tests. No database, compiler or raw rides required."""

from pathlib import Path
from itertools import product
import gzip
import json
import re
import base64
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def check():
    public = (ROOT / "docs/index.html").read_text(encoding="utf8")
    match = re.search(r"window.CITYFLOW=(\{.+?\})</script>", public)
    if not match:
        raise ValueError("Missing static archive")
    archive = json.loads(match.group(1))
    days = range(1, 31)
    modes = range(3)
    expected = {"map", "streets", "config", "history", "od?day=0"}
    expected.update(f"observed{day}" for day in days)
    expected.update(f"month{i}-{j}" for i, j in product(modes, modes))
    expected.update(
        f"{kind}{i}-{d}"
        for kind, i, d in product(["forecast", "response"], modes, days)
    )
    expected.update(f"prediction{i}-{j}-{d}" for i, j, d in product(modes, modes, days))
    assert set(archive) == expected

    def load(key):
        return json.loads(
            gzip.decompress(base64.b64decode(archive[key], validate=True))
        )

    assert load("history") == {"runs": [], "diffs": []}
    config = load("config")
    assert config["database"] == "离线样本"
    assert [s["id"] for s in config["stations"]] == load("streets")["ids"]
    assert len(config["stations"]) == 83
    for key in (
        "quality",
        "forecast",
        "network",
        "road_study",
        "holdout",
        "paired",
        "sweep",
        "sensitivity",
        "month",
        "sources",
    ):
        src = json.loads((ROOT / "reports" / f"{key}.json").read_text(encoding="utf8"))
        assert src == (
            load("streets")["summary"] if key == "network" else config[key]
        ), key
    study = config["road_study"]
    assert {(r["routing"], r["model"], r["trucks"]) for r in study["rows"]} == set(
        product(modes, modes, range(1, 7))
    )
    assert len(study["rows"]) == 54
    for i in modes:
        rows = [
            r for r in study["rows"] if r["routing"] == i and r["km"] <= study["budget"]
        ]
        assert (
            min(rows, key=lambda r: (r["miss"] + 0.5 * r["blocked"], r["km"]))
            == study["winners"][i]
        )
    for i, j in product(modes, modes):
        month = load(f"month{i}-{j}")
        for day in days:
            result = load(f"prediction{i}-{j}-{day}")
            assert len(result["frames"]) == 96
            assert {k: result[k] for k in month["days"][day - 1][2]} == month["days"][
                day - 1
            ][2]
            if i == 2:
                assert all(
                    360 <= job[0] < 600 or 960 <= job[0] < 1200
                    for job in result["jobs"]
                )
    tracked = (
        subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        .decode()
        .split(chr(0))
    )
    for path in tracked:
        assert not re.search(
            r"(^|/)(data|vendor|node_modules|dist|\.env|私人材料)(/|$)|\.(key|pem|zip|log|duckdb|pbf|npy|parquet)$|演示提纲",
            path,
            re.I,
        ), path
    print(
        "Public archive verified: 270 daily forecasts, 9 monthly summaries and 54 candidates."
    )


if __name__ == "__main__":
    check()
