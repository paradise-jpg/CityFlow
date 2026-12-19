"""Self-contained noncommercial portfolio. Only aggregated outputs, no raw trips or database files."""

import gzip
import base64
import json
import re
from . import DATA, ROOT, read
from .analytics import config, od
from .sim import DEFAULT, results, run_month


def bundle():
    dist = ROOT / "web/dist"
    html = (dist / "index.html").read_text(encoding="utf8")
    js = (dist / re.search('src="/([^"]+.js)"', html).group(1)).read_text(
        encoding="utf8"
    )
    css = (dist / re.search('href="/([^"]+.css)"', html).group(1)).read_text(
        encoding="utf8"
    )

    def encode(obj):
        text = json.dumps(
            obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False
        )
        return base64.b64encode(
            gzip.compress(text.encode(), compresslevel=3, mtime=0)
        ).decode()

    archive = {
        "config": encode(dict(config(), database="离线样本")),
        "streets": encode(read(DATA / "streets.json")),
        "map": encode(read(DATA / "map.json")),
        "history": encode(dict(runs=[], diffs=[])),
        "od?day=0": encode(od(0)),
    }
    for routing in range(3):
        for m in range(3):
            cfg = dict(DEFAULT, model=m, routing=routing)
            archive[f"month{routing}-{m}"] = encode(run_month(cfg))
            for d in range(1, 31):
                result = results(dict(cfg, day=d))
                baseline, response, prediction = result["policies"]
                if not routing and not m:
                    archive[f"observed{d}"] = encode([result["actual"], baseline])
                if not routing:
                    archive[f"forecast{m}-{d}"] = encode(result["forecast"])
                if not m:
                    archive[f"response{routing}-{d}"] = encode(response)
                archive[f"prediction{routing}-{m}-{d}"] = encode(prediction)
    html = re.sub(r'<script type="module".+?</script>', "", html)
    html = re.sub(
        r'<link rel="stylesheet".+?>', lambda m: "<style>" + css + "</style>", html
    )
    code = (
        "<script>window.CITYFLOW="
        + json.dumps(archive, separators=(",", ":"))
        + "</script>"
    )
    code += (
        '<script type="module">' + js.replace("</script>", r"<\/script>") + "</script>"
    )
    licenses = "\n".join(
        (ROOT / "web/node_modules" / p / "LICENSE").read_text(encoding="utf8")
        for p in ("vue", "lucide-vue-next")
    )
    html = html.replace(
        "</body>", code + "<!--\n" + licenses.replace("--", "–") + "\n--></body>"
    )
    export = ROOT / "CityFlow-作品演示.html"
    export.write_text(html, encoding="utf8")
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs/index.html").write_bytes(export.read_bytes())
    print(len(archive), export.stat().st_size, "bytes")


if __name__ == "__main__":
    bundle()
