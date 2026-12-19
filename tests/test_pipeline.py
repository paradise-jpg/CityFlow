import unittest
import io
import csv
from flow import read, DATA, REPORT
from flow.sim import DEFAULT, results, CAP
from flow.model import features
from flow.api import app
from fastapi.testclient import TestClient
import numpy as np


class TestStudy(unittest.TestCase):
    def test_holdout_protocol(self):
        import hashlib

        h = read(REPORT / "holdout.json")
        self.assertEqual(
            h["protocol"],
            hashlib.sha256(
                (REPORT / "protocol.json").read_text(encoding="utf8").encode()
            ).hexdigest(),
        )
        self.assertEqual(h["rides"], 98879)
        for r in h["rows"]:
            self.assertEqual(r["score"], r["miss"] + 0.5 * r["blocked"])
            self.assertEqual(r["within"], r["km"] <= h["budget"])

    def test_labels(self):
        q = read(REPORT / "quality.json")
        self.assertEqual(sum(q["quality"].values()), 1366187)
        self.assertEqual(sum(v[1] for v in q["months"]), q["quality"]["ok"])
        self.assertEqual(len(CAP), q["stations"])

    def test_forecast(self):
        a = np.load(DATA / "observed.npy")
        p = np.load(DATA / "forecasts.npy")
        self.assertTrue(np.isfinite(p).all() and p.min() >= 0)
        self.assertEqual(int(a[:, :, :, 0].sum()), 110712)
        np.testing.assert_array_equal(p[7:, 0], a[:-7])
        for k, m in enumerate(read(REPORT / "forecast.json")["models"]):
            self.assertAlmostEqual(abs(p[:, k] - a).mean(), m["mae"], places=4)

    def test_features_past_only(self):
        c = np.random.default_rng(7).random((33, 24, 5, 2))
        before = features(c, 30)[0]
        c[30:] = 123456
        np.testing.assert_array_equal(before, features(c, 30)[0])

    def test_decomposition(self):
        p = read(REPORT / "paired.json")
        self.assertEqual(sum(s["gap"] for s in p["stations"]), sum(p["all"]))
        self.assertEqual(sum(p["all"]), 48)
        self.assertEqual(len(read(REPORT / "sweep.json")), 18)
        self.assertEqual(len(read(REPORT / "sensitivity.json")), 30)


class TestAPI(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_run(self):
        r = self.client.post("/api/run", json=DEFAULT).json()
        self.assertEqual(r, results(DEFAULT))

    def test_od(self):
        r = self.client.get("/api/od").json()
        self.assertEqual(sum(row[2] for row in r["rows"]), 110712)
        self.assertEqual(sum(row[1] for row in r["hourly"]), 110712)

    def test_exports(self):
        for k, count in [
            ("month", 90),
            ("stations", 249),
            ("tasks", sum(len(r["jobs"]) for r in results(DEFAULT)["policies"])),
        ]:
            r = self.client.post("/api/export/" + k, json=DEFAULT)
            self.assertEqual(
                len(list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))),
                count + 1,
            )

    def test_bounds(self):
        for k, v in [
            ("day", 31),
            ("day", False),
            ("trucks", 0),
            ("limit", 21),
            ("shock", 3),
            ("model", -1),
            ("fill", 90),
            ("other", 1),
        ]:
            self.assertEqual(
                self.client.post("/api/run", json={**DEFAULT, k: v}).status_code, 422
            )

    def test_cross_origin(self):
        r = self.client.post(
            "/api/run", json=DEFAULT, headers={"origin": "https://example.com"}
        )
        self.assertEqual(r.status_code, 403)

    def test_no_database(self):
        self.assertEqual(
            self.client.post(
                "/api/save", json={"label": "test", "config": DEFAULT}
            ).status_code,
            409,
        )

    def test_private_paths(self):
        for path in [
            "/data/admin.key",
            "/data/mysql.log",
            "/flow/api.py",
            "/data/trips.parquet",
        ]:
            self.assertEqual(self.client.get(path).status_code, 404)
