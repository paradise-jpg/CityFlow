import os
import zipfile
import shutil
import hashlib
from . import ROOT, DATA, REPORT, write, read
import duckdb
import shapefile


def geometry():
    layers = {"water": [], "minor": [], "major": []}
    for part in ("roads", "areawater"):
        src = next((DATA / "raw").glob("*" + part + ".zip"))
        r = shapefile.Reader(str(src))
        for rec in r.iterShapeRecords():
            geom = rec.shape
            x, y, u, v = geom.bbox
            if u < -74.119 or x > -73.99 or v < 40.665 or y > 40.785:
                continue
            kind = (
                "water"
                if part == "areawater"
                else ("major" if rec.record.MTFCC in ["S1100", "S1200"] else "minor")
            )
            paths = []
            for i, j in zip(geom.parts, list(geom.parts[1:]) + [len(geom.points)]):
                pts = [[round(lon, 5), round(lat, 5)] for lon, lat in geom.points[i:j]]
                if pts:
                    paths.append(pts)
            layers[kind].append(paths)
    write(DATA / "map.json", layers)


def main():
    os.chdir(ROOT)
    stage = DATA / "stage"
    stage.mkdir(exist_ok=True)
    manifest = read(REPORT / "sources.json")
    assert len(manifest) == 17
    for obj in manifest:
        path = DATA / "raw" / obj["file"]
        if hashlib.sha256(path.read_bytes()).hexdigest() != obj["sha256"]:
            raise ValueError(path)
        if not path.name.startswith("JC"):
            continue
        with zipfile.ZipFile(path) as z:
            csv = [
                x
                for x in z.namelist()
                if x.endswith(".csv") and not x.startswith("__MACOSX")
            ]
            assert len(csv) == 1
            with (
                z.open(csv[0]) as src,
                (stage / (path.name[:9] + ".csv")).open("wb") as dst,
            ):
                shutil.copyfileobj(src, dst)
    db = duckdb.connect(str(DATA / "city.duckdb"))
    db.execute("SET threads=4;SET memory_limit='1500MB'")
    db.execute((ROOT / "sql" / "clean.sql").read_text(encoding="utf8"))

    def q(sql):
        return db.execute(sql).fetchall()

    stations = [
        dict(id=i, name=n, lon=round(x, 6), lat=round(y, 6), aug=a)
        for i, n, x, y, a in q("select * from stations order by id")
    ]
    quality = dict(q("select verdict,count(*) from tagged group by verdict"))
    months = q(
        "select strftime(t,'%Y-%m'), count(*),count(*) filter(where kind='electric_bike'),count(*) filter(where segment='member'),round(median(epoch(e-t)/60),1) from trips group by 1 order by 1"
    )
    days = q(
        "select strftime(t,'%Y-%m-%d'),count(*) from trips where t>='2025-09-01' group by 1 order by 1"
    )
    quality["cohort"] = quality["ok"] - sum(row[1] for row in months)
    quality["ok"] -= quality["cohort"]
    print(
        "Quality",
        quality,
        "stations",
        len(stations),
        "months",
        months,
        "days",
        days,
        flush=True,
    )
    assert len(days) == 30 and len(months) == 15 and len(stations) > 50
    write(DATA / "stations.json", stations)
    write(
        REPORT / "quality.json",
        dict(quality=quality, months=months, days=days, stations=len(stations)),
    )
    db.execute("drop table tagged; checkpoint")
    db.close()
    geometry()
    for obj in manifest:
        if obj["file"].startswith("JC"):
            (stage / (obj["file"][:9] + ".csv")).unlink(missing_ok=True)


if __name__ == "__main__":
    main()
