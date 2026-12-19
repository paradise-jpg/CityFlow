"""Allow-list release contents, excluding raw source records and private runtime state."""

from pathlib import Path
import zipfile
import json
import gzip
import base64
import re
import hashlib

root = Path(__file__).resolve().parents[1]
patterns = """README.md README.en.md .github/workflows/*.yml docs/*.png docs/index.html docs/.nojekyll THIRD_PARTY.txt .gitignore .gitattributes *.cmd *.py requirements.txt
web/package*.json web/index.html web/tsconfig.json web/vite.config.ts web/src/*
native/*.c sql/*.sql scripts/*.py flow/*.py tests/*.c tests/*.cmd tests/*.py reports/*.csv
reports/*.json reports/test.log docs/*.md data/streets.json""".split()


def package():
    html = (root / "CityFlow-作品演示.html").read_text(encoding="utf8")
    archive = json.loads(
        re.search(r"window.CITYFLOW=(\{.+?\})</script>", html).group(1)
    )
    assert len(archive) == 494
    for key, value in archive.items():
        raw = gzip.decompress(base64.b64decode(value))
        if key == "streets":
            assert raw == (root / "data/streets.json").read_bytes()
        if key.startswith("prediction"):
            assert b'"frames":' in raw and b'"jobs":' in raw
    files = sorted(
        {
            p
            for pattern in patterns
            for p in root.glob(pattern)
            if p.is_file() and p.name != "演示提纲.md"
        }
    )
    path = root / "CityFlow-源码与报告.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, "CityFlow/" + p.relative_to(root).as_posix())
    with zipfile.ZipFile(path) as z:
        assert z.testzip() is None
        assert all(
            "CityFlow/" + p in z.namelist()
            for p in [
                "data/streets.json",
                "web/src/RoadLab.vue",
                "reports/road_study.csv",
                "tests/test_streets.py",
                "docs/路网与排班.md",
            ]
        )
    print(
        len(files),
        "files",
        path.stat().st_size,
        "bytes",
        hashlib.sha256(path.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    package()
