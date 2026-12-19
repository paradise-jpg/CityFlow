from . import DATA, REPORT, read
from .sim import sites, DEFAULT, LABELS
import duckdb
from functools import lru_cache
from datetime import date, timedelta


def config():
    return dict(
        stations=sites,
        default=DEFAULT,
        strategies=LABELS,
        **{
            name: read(REPORT / (name + ".json"))
            for name in (
                "quality",
                "forecast",
                "month",
                "sweep",
                "sources",
                "paired",
                "sensitivity",
                "holdout",
                "road_study",
            )
        },
    )


@lru_cache(maxsize=32)
def od(day):
    where = "t>=? AND t<?"
    start = date(2025, 9, day or 1)
    args = [start, start + timedelta(days=1 if day else 30)]
    with duckdb.connect(str(DATA / "city.duckdb"), read_only=True) as db:
        pairs = db.execute(
            f"""SELECT src,dst,count(*) AS rides, round(median(epoch(e-t)/60),1),
         count(*) filter(where kind='electric_bike'),count(*) filter(where segment='member')
         FROM trips WHERE {where} GROUP BY 1,2 ORDER BY rides DESC,src,dst""",
            args,
        ).fetchall()
        byHour = db.execute(
            f"""SELECT hour(t),count(*),count(*) filter(where kind='electric_bike'),
          count(*) filter(where segment='member') FROM trips WHERE {where} GROUP BY 1 ORDER BY 1""",
            args,
        ).fetchall()
    return dict(rows=pairs, hourly=byHour)
