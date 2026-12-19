import ctypes as C
import math
import csv
from functools import lru_cache
from . import DATA, ROOT, REPORT, write, read
import numpy as np

sites = read(DATA / "stations.json")
N = len(sites)
assert N <= 128
for v in sites:
    v["cap"] = int(12 + round(math.sqrt(v["aug"]) / 2.6))
CAP = np.array([s["cap"] for s in sites], dtype="int32")
DEPOT = next(i for i, s in enumerate(sites) if s["id"] == "JC115")
coords = np.array([[s["lon"] * 84400, s["lat"] * 111100] for s in sites])
DIST = np.ascontiguousarray(
    np.rint(np.linalg.norm(coords[:, None] - coords[None, :], axis=2) * 1.25),
    dtype="int32",
)
_FORECAST = np.load(DATA / "forecasts.npy", mmap_mode="r")
_OBS = np.load(DATA / "observed.npy", mmap_mode="r")
lib = C.CDLL(str(ROOT / "native" / "dispatch.dll"))
p, i = C.c_void_p, C.c_int
lib.replay.argtypes = [i, i, p, p, p, p, i, i, i, i, i, p, p, p, p]
lib.replay.restype = i
LABELS = ["无调度", "库存响应", "预测调度"]
DEFAULT = {
    "day": 18,
    "trucks": 3,
    "limit": 10,
    "fill": 50,
    "model": 2,
    "shock": 0,
    "routing": 0,
}
ALLOWED = dict(
    day=range(1, 31),
    trucks=range(1, 7),
    limit=range(4, 21),
    fill=range(25, 76),
    model=range(3),
    shock=range(3),
    routing=range(3),
)


@lru_cache(1)
def streets():
    obj = read(DATA / "streets.json")
    if obj["ids"] != [s["id"] for s in sites]:
        raise ValueError("路网站点版本不匹配")
    matrix = np.ascontiguousarray(obj["distance"], dtype="int32")
    if (
        matrix.shape != (N, N)
        or matrix.min() != 0
        or matrix.max() > 100000
        or np.count_nonzero(matrix) != N * (N - 1)
    ):
        raise ValueError("路网矩阵不完整")
    return matrix


def shifts(routing):
    # Idle trucks keep their position and cargo. No phantom trip at a shift change.
    return np.array(
        [routing != 2 or 12 <= slot < 20 or 32 <= slot < 40 for slot in range(48)],
        dtype="int32",
    )


def validate(obj):
    if not isinstance(obj, dict) or set(obj) != set(DEFAULT):
        raise ValueError("实验参数不完整")
    for k, v in obj.items():
        if type(v) is not int or v not in ALLOWED[k]:
            raise ValueError("超出实验范围 " + k)
    return obj


@lru_cache(90)
def day_events(day, shock):
    a = np.load(DATA / f"day{day:02}.npy")
    if shock:
        # hypothetical extra requests, known only to the event engine
        lo, hi = (420, 540) if shock == 1 else (1020, 1140)
        extra = a[(a[:, 0] >= lo) & (a[:, 0] < hi)][::3]
        a = np.concatenate((a, extra))
        a = a[np.argsort(a[:, 0], kind="stable")]
    check_events(a)
    return a


def check_events(a):
    if (
        a.ndim != 2
        or a.shape[1] != 4
        or a.dtype != np.int32
        or not a.flags.c_contiguous
    ):
        raise ValueError("事件文件格式异常")
    if not (
        np.all(np.diff(a[:, 0]) >= 0)
        and np.all(a[:, 1] > a[:, 0])
        and a[:, 0].min() >= 0
        and a[:, 0].max() < 1440
        and a[:, 2:].min() >= 0
        and a[:, 2:].max() < N
    ):
        raise ValueError("事件边界异常")


def simulate(config, policy):
    validate(config)
    day = config["day"]
    a = day_events(day, config["shock"])
    pred = _FORECAST[day - 1, config["model"]]
    return engine(config, policy, a, pred)


def engine(config, policy, a, pred):
    check_events(a)
    active = shifts(config["routing"])
    distance = streets() if config["routing"] else DIST
    if pred.shape != (24, N, 2) or not np.isfinite(pred).all():
        raise ValueError("预测矩阵异常")
    hourly = pred[:, :, 0] - pred[:, :, 1]
    # Rolling one-hour target at :00 and :30. Trim the final horizon at midnight.
    net = np.empty((48, N), dtype="float64")
    net[::2] = hourly
    net[1::2] = (hourly + np.vstack([hourly[1:], np.zeros(N)])) / 2
    snap = np.zeros((96, N, 7), dtype="int32")
    frames = np.zeros((96, 9), dtype="int32")
    tasks = np.zeros((48 * 6, 11), dtype="int32")
    res = lib.replay(
        N,
        len(a),
        a.ctypes.data,
        CAP.ctypes.data,
        distance.ctypes.data,
        net.ctypes.data,
        policy,
        config["trucks"],
        config["limit"],
        config["fill"],
        DEPOT,
        snap.ctypes.data,
        frames.ctypes.data,
        tasks.ctypes.data,
        active.ctypes.data,
    )
    if res < 0:
        raise ArithmeticError(f"仿真内部校验失败 {res}")
    return frames, snap, tasks[:res]


def brief(f, t):
    return dict(
        requests=int(f[1]),
        miss=int(f[2]),
        blocked=int(f[3]),
        pending=int(f[4]),
        cargo=int(f[6]),
        moved=int(f[7]),
        km=round(float(f[8]) / 1000, 2),
        tasks=len(t),
    )


def results(cfg):
    out = []
    for k in range(3):
        f, s, t = simulate(cfg, k)
        out.append(
            dict(
                **brief(f[-1], t), frames=f.tolist(), sites=s.tolist(), jobs=t.tolist()
            )
        )
    d = cfg["day"] - 1
    return dict(
        config=cfg,
        policies=out,
        actual=_OBS[d].astype(int).tolist(),
        forecast=_FORECAST[d, cfg["model"]].round(2).tolist(),
    )


def run_month(cfg):
    days = []
    meters = [0, 0, 0]
    for d in range(1, 31):
        row = []
        for k in range(3):
            f, s, t = simulate(dict(cfg, day=d), k)
            meters[k] += int(f[-1, 8])
            row.append(brief(f[-1], t))
        days.append(row)
    totals = [
        {key: round(sum(v[k][key] for v in days), 2) for key in days[0][0]}
        for k in range(3)
    ]
    if cfg["routing"]:
        for k, total in enumerate(totals):
            total["km"] = round(meters[k] / 1000, 2)
    return dict(days=days, totals=totals)


def audit():
    month = run_month(DEFAULT)
    print(month["totals"])
    write(REPORT / "month.json", month)
    rows = []
    for model in range(3):
        for trucks in range(1, 7):
            mm = run_month(dict(DEFAULT, model=model, trucks=trucks))
            row = mm["totals"][2]
            rows.append(
                dict(
                    model=model,
                    trucks=trucks,
                    **row,
                    vsReactive=mm["totals"][1]["miss"] - row["miss"],
                    worseDays=sum(
                        day[2]["miss"] > day[1]["miss"] for day in mm["days"]
                    ),
                )
            )
    write(REPORT / "sweep.json", rows)
    with (REPORT / "sweep.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(rows[2::6])
    print("day 18", month["days"][17])


if __name__ == "__main__":
    audit()
