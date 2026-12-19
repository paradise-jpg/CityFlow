import unittest
from flow import read, DATA, REPORT
from flow.sim import N, streets, DEFAULT, run_month
from flow.road_study import recost
from flow.street import shortest, meters, direction, turn_ok
from flow.api import app
from fastapi.testclient import TestClient


class TestStreets(unittest.TestCase):
    def test_turn_state(self):
        graph = {1: [(2, 1, 11), (3, 2, 13)], 2: [(4, 1, 24)], 3: [(2, 2, 32)]}
        # Arriving at 2 via the cheapest edge bars the onward turn.
        self.assertEqual(shortest(graph, 1, [4], {}, {})[4][0], 2)
        self.assertEqual(
            shortest(graph, 1, [4], {(2, 11): {(24, "no_right_turn")}}, {})[4][0], 5
        )
        self.assertEqual(shortest(graph, 1, [4], {}, {(2, 11): {23}})[4][0], 5)
        with self.assertRaises(ValueError):
            shortest(graph, 4, [1], {}, {})
        self.assertTrue(turn_ok(2, 15, 15, 1, 3, {(2, 15): {(15, "no_u_turn")}}, {}))
        self.assertFalse(turn_ok(2, 15, 15, 1, 1, {(2, 15): {(15, "no_u_turn")}}, {}))

    def test_direction(self):
        self.assertEqual(direction({"oneway": "-1"}), -1)
        self.assertEqual(direction({"junction": "roundabout"}), 1)
        self.assertEqual(direction({"junction": "roundabout", "oneway": "no"}), 0)

    def test_geometry(self):
        net = read(DATA / "streets.json")
        points = net["points"]
        routes = net["routes"]
        mat = streets()
        self.assertEqual(len(routes), N * N)
        nodes = [routes[i * N + i][0] for i in range(N)]
        self.assertEqual(len(set(nodes)), N)
        for k, path in enumerate(routes):
            i, j = divmod(k, N)
            self.assertEqual((path[0], path[-1]), (nodes[i], nodes[j]))
            cm = sum(
                max(1, round(100 * meters(points[u], points[v])))
                for u, v in zip(path, path[1:])
            )
            self.assertEqual(round(cm / 100), mat[i, j])
        self.assertEqual(int((mat != mat.T).sum()), 2 * net["summary"]["asymmetric"])

    def test_comparison(self):
        study = read(REPORT / "road_study.json")
        self.assertEqual(recost(), study["recost"])
        self.assertEqual(len(study["rows"]), 54)
        for mode, r in enumerate(study["winners"]):
            rows = [
                x
                for x in study["rows"]
                if x["routing"] == mode and x["km"] <= study["budget"]
            ]
            self.assertEqual(
                r, min(rows, key=lambda x: (x["miss"] + 0.5 * x["blocked"], x["km"]))
            )
            plan = run_month(
                dict(DEFAULT, trucks=r["trucks"], model=r["model"], routing=mode)
            )["totals"][2]
            for field in ["miss", "blocked", "moved", "tasks"]:
                self.assertEqual(r[field], plan[field])
            self.assertLessEqual(
                abs(plan["km"] - r["km"]), 0.15 if mode == 0 else 0.0051
            )

    def test_api(self):
        client = TestClient(app)
        self.assertEqual(
            client.get("/api/streets").json()["distance"], streets().tolist()
        )
        self.assertEqual(
            client.post("/api/run", json=dict(DEFAULT, routing=3)).status_code, 422
        )
        old = DEFAULT.copy()
        del old["routing"]
        self.assertEqual(
            client.post("/api/run", json=old).json()["config"]["routing"], 0
        )
        import csv
        import io

        for mode in (1, 2):
            res = client.post("/api/export/tasks", json=dict(DEFAULT, routing=mode))
            rows = list(csv.reader(io.StringIO(res.content.decode("utf-8-sig"))))
            self.assertGreater(len(rows), 1)
            for line in rows[1:]:
                self.assertEqual(int(line[-4]), int(line[-3]) + int(line[-2]))
            cfg = dict(DEFAULT, routing=mode)
            self.assertEqual(client.post("/api/month", json=cfg).json(), run_month(cfg))
