"""Independent event reconciliation tests for all 30 days and three demand variants."""

import unittest
from collections import Counter, defaultdict
from flow.sim import (
    simulate,
    day_events,
    DEFAULT,
    run_month,
    read,
    REPORT,
    DIST,
    streets,
    CAP,
    DEPOT,
)
import numpy as np


def reconcile(cfg, policy):
    f, s, t = simulate(cfg, policy)
    matrix = streets() if cfg["routing"] else DIST
    cap = CAP.tolist()
    inv = [(c * cfg["fill"] + 50) // 100 for c in cap]
    pool = sum(inv)
    idle = [0] * len(cap)
    trucks = [0] * cfg["trucks"]
    loc = [DEPOT] * cfg["trucks"]
    seen = set()
    doing = defaultdict(list)
    returns = defaultdict(Counter)
    orders = defaultdict(list)
    req = fail = blocked = live = meters = moved = 0
    for x, y, a, b in day_events(cfg["day"], cfg["shock"]).tolist():
        orders[x].append((a, b, y))
    for task in t.tolist():
        start, v, home, a, b, pick, end, qty, loaded, dropped, dist = task
        assert (
            start % 30 == 0
            and start < pick < end < start + 30
            and (v, start) not in seen
        )
        seen.add((v, start))
        assert loc[v] == home and int(matrix[home, a] + matrix[a, b]) == dist
        assert pick == start + 3 + (matrix[home, a] + 349) // 350
        assert end == pick + 3 + (matrix[a, b] + 349) // 350
        if cfg["routing"] == 2:
            assert 360 <= start < 600 or 960 <= start < 1200
        assert 0 <= loaded <= qty <= cfg["limit"] and a != b
        loc[v] = b
        for dt in (start, pick, end):
            doing[dt].append(task)
    for m in range(1440):
        for a, amount in returns[m].items():
            live -= amount
            blocked += max(0, amount - max(0, cap[a] - inv[a] - idle[a]))
            idle[a] += amount
        for a, count in enumerate(idle):
            if count:
                actual = min(count, cap[a] - inv[a])
                idle[a] -= actual
                inv[a] += actual
        for start, v, home, a, b, pick, end, qty, loaded, dropped, dist in doing[m]:
            if start == m:
                meters += dist
            elif pick == m:
                assert loaded == min(qty, inv[a], cfg["limit"] - trucks[v])
                inv[a] -= loaded
                trucks[v] += loaded
            else:
                assert dropped == min(cap[b] - inv[b], trucks[v])
                inv[b] += dropped
                trucks[v] -= dropped
                moved += dropped
        for a, b, y in orders[m]:
            req += 1
            if inv[a]:
                inv[a] -= 1
                live += 1
                returns[y][b] += 1
            else:
                fail += 1
        if m % 15 == 14:
            assert min(trucks) >= 0 and max(trucks) <= cfg["limit"]
            assert sum(inv) + sum(idle) + live + sum(trucks) == pool
            assert [
                sum(inv),
                req,
                fail,
                blocked,
                sum(idle),
                live,
                sum(trucks),
                moved,
                meters,
            ] == f[m // 15].tolist()
            assert (
                inv == s[m // 15, :, 0].tolist() and idle == s[m // 15, :, 6].tolist()
            )
            assert s[m // 15, :, 1:4].sum(axis=0).tolist() == [req, fail, blocked]


class TestReplay(unittest.TestCase):
    def test_baseline_no_look_ahead(self):
        for policy in (0, 1):
            a = simulate(DEFAULT, policy)
            b = simulate(dict(DEFAULT, model=0), policy)
            for x, y in zip(a, b):
                np.testing.assert_array_equal(x, y)

    def test_no_foreknowledge_of_peak(self):
        for shock, upto in [(1, 28), (2, 68)]:
            a = simulate(DEFAULT, 2)[0]
            b = simulate(dict(DEFAULT, shock=shock), 2)[0]
            np.testing.assert_array_equal(a[:upto], b[:upto])
            self.assertGreater(b[-1, 1], a[-1, 1])

    def test_reference_month(self):
        self.assertEqual(run_month(DEFAULT), read(REPORT / "month.json"))

    def test_network_reconciliation(self):
        for routing in (1, 2):
            for day in range(1, 31):
                for policy in (1, 2):
                    with self.subTest(day=day, routing=routing, policy=policy):
                        reconcile(
                            dict(
                                DEFAULT,
                                day=day,
                                routing=routing,
                                model=day % 3,
                                trucks=1 + day % 6,
                            ),
                            policy,
                        )

    def test_extreme_configs(self):
        for fill in (25, 75):
            for vehicles in (1, 6):
                for limit in (4, 20):
                    reconcile(
                        dict(DEFAULT, trucks=vehicles, limit=limit, fill=fill, shock=2),
                        2,
                    )


def create_case(day, shock):
    def case(self):
        cfg = dict(
            DEFAULT, day=day, shock=shock, model=day % 3, trucks=1 + (day + shock) % 6
        )
        for k in range(3):
            with self.subTest(policy=k):
                reconcile(cfg, k)

    return case


for day in range(1, 31):
    for shock in range(3):
        setattr(TestReplay, f"test_day_{day:02}_shock_{shock}", create_case(day, shock))
