"""Download only the official monthly archives and county geometry."""

from pathlib import Path
import concurrent.futures
import subprocess
import zipfile
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw"
OUT.mkdir(exist_ok=True, parents=True)
jobs = {}
for year, months in [(2024, range(7, 13)), (2025, range(1, 10))]:
    for month in months:
        name = f"JC-{year}{month:02}-citibike-tripdata.csv.zip"
        jobs[name] = "https://s3.amazonaws.com/tripdata/" + name
for layer in ("roads", "areawater"):
    name = f"tl_2024_34017_{layer}.zip"
    jobs[name] = f"https://www2.census.gov/geo/tiger/TIGER2024/{layer.upper()}/" + name


def download(item):
    name, url = item
    dest = OUT / name
    if not dest.exists():
        temp = dest.with_suffix(".part")
        subprocess.run(
            [
                "curl.exe",
                "-fLsS",
                "--connect-timeout",
                "15",
                "--max-time",
                "90",
                "--retry",
                "2",
                "-o",
                str(temp),
                url,
            ],
            check=True,
        )
        if not zipfile.is_zipfile(temp):
            raise ValueError(name)
        temp.replace(dest)
    size = dest.stat().st_size
    sha = hashlib.sha256(dest.read_bytes()).hexdigest()
    print(name, size, flush=True)
    return dict(file=name, url=url, bytes=size, sha256=sha)


if __name__ == "__main__":
    items = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for job in concurrent.futures.as_completed(
            [pool.submit(download, it) for it in jobs.items()]
        ):
            try:
                items.append(job.result())
            except Exception as exc:
                print(exc, flush=True)
    if len(items) != len(jobs):
        raise SystemExit(1)
    manifest = ROOT / "reports" / "sources.json"
    items.sort(key=lambda x: x["file"])
    if manifest.exists():
        baseline = json.loads(manifest.read_text(encoding="utf8"))
        if items != sorted(baseline, key=lambda x: x["file"]):
            raise ValueError(
                "Archive details differ from the published checksums. Review the data revision before rebuilding."
            )
    else:
        manifest.write_text(json.dumps(items, indent=2), encoding="utf8")
