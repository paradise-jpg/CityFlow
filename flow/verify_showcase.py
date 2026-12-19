"""Compare the compressed offline player to live engine runs without a browser."""

from . import ROOT
from .sim import DEFAULT, results, run_month
import base64
import gzip
import json
import re


def verify():
    html = (ROOT / "CityFlow-作品演示.html").read_text(encoding="utf8")
    archive = json.loads(
        re.search(r"window.CITYFLOW=(\{.+?\})</script>", html).group(1)
    )

    def load(key):
        return json.loads(gzip.decompress(base64.b64decode(archive[key])))

    count = 0
    for routing in range(3):
        for model in range(3):
            cfg = dict(DEFAULT, model=model, routing=routing)
            assert load(f"month{routing}-{model}") == run_month(cfg)
            for d in range(1, 31):
                actual, base = load(f"observed{d}")
                reactive = load(f"response{routing}-{d}")
                predict = load(f"prediction{routing}-{model}-{d}")
                forecast = load(f"forecast{model}-{d}")
                params = dict(cfg, day=d)
                assert results(params) == dict(
                    config=params,
                    actual=actual,
                    forecast=forecast,
                    policies=[base, reactive, predict],
                ), params
                count += 1
    print(count, "daily runs and 9 monthly summaries match all engine fields.")


if __name__ == "__main__":
    verify()
