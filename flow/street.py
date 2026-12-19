"""Offline directed street matrix, with node-via restrictions and physical access filters."""

import hashlib
import heapq
import math
import subprocess
import collections
import csv
from . import DATA, REPORT, write, read

NAME = "new-jersey-250101.osm.pbf"
URL = "https://download.geofabrik.de/north-america/us/" + NAME
PBF = DATA / "raw" / NAME
SIZE = 149248881
BOUNDS = (-74.101, 40.693, -74.014, 40.767)
TYPES = set(
    "trunk primary secondary tertiary residential unclassified living_street service trunk_link primary_link secondary_link tertiary_link".split()
)


def inside(x, y):
    return BOUNDS[0] <= x <= BOUNDS[2] and BOUNDS[1] <= y <= BOUNDS[3]


def meters(a, b):
    return math.hypot((a[0] - b[0]) * 84400, (a[1] - b[1]) * 111100)


def allowed(t):
    for k in ("motorcar", "motor_vehicle", "vehicle", "access"):
        if k in t:
            return t.get(k) in (
                "yes",
                "designated",
                "permissive",
                "destination",
                "delivery",
            )
    return True


def direction(t):
    v = t.get("oneway:motor_vehicle", t.get("oneway", ""))
    if v in ("no", "false", "0"):
        return 0
    if v == "-1":
        return -1
    if v in ("yes", "1", "true") or t.get("junction") == "roundabout":
        return 1
    return 0


def extract():
    import osmium as osm

    graph = collections.defaultdict(list)
    xy = {}
    banned = set()
    names = {}
    anchors = set()
    one_way = 0
    for obj in (
        osm.FileProcessor(str(PBF), osm.osm.NODE | osm.osm.WAY)
        .with_locations()
        .with_filter(osm.filter.KeyFilter("highway", "barrier"))
    ):
        if obj.is_node():
            if "barrier" in obj.tags and inside(obj.location.lon, obj.location.lat):
                if not allowed(obj.tags) or obj.tags.get("barrier") in (
                    "bollard",
                    "block",
                    "jersey_barrier",
                    "wall",
                    "cycle_barrier",
                    "fence",
                    "bus_trap",
                ):
                    banned.add(obj.id)
            continue
        h = obj.tags.get("highway")
        if h not in TYPES or len(obj.nodes) < 2:
            continue
        if not any(n.location.valid() and inside(n.lon, n.lat) for n in obj.nodes):
            continue
        t = dict(obj.tags)
        if (
            not allowed(t)
            or t.get("area") == "yes"
            or t.get("service")
            in [
                "driveway",
                "parking_aisle",
                "drive-through",
                "emergency_access",
                "private",
            ]
        ):
            continue
        d = direction(t)
        if d:
            one_way += 1
        names[obj.id] = t.get("name", t.get("ref", "未命名道路"))
        last = None
        for node in obj.nodes:
            if (
                not node.location.valid()
                or not inside(node.lon, node.lat)
                or node.ref in banned
            ):
                last = None
                continue
            v = node.ref
            xy[v] = (node.lon, node.lat)
            if h != "trunk" and not h.endswith("_link"):
                anchors.add(v)
            if last is not None and last != v:
                length = max(1, round(100 * meters(xy[last], xy[v])))
                if d >= 0:
                    graph[last].append((v, length, obj.id))
                if d <= 0:
                    graph[v].append((last, length, obj.id))
            last = v
    forbid = collections.defaultdict(set)
    only = collections.defaultdict(set)
    skipped = 0
    for rel in osm.FileProcessor(str(PBF), osm.osm.RELATION).with_filter(
        osm.filter.TagFilter(("type", "restriction"))
    ):
        frm = [m.ref for m in rel.members if m.role == "from" and m.type == "w"]
        to = [m.ref for m in rel.members if m.role == "to" and m.type == "w"]
        via = [m.ref for m in rel.members if m.role == "via" and m.type == "n"]
        if not any(k in names for k in frm):
            continue
        reason = rel.tags.get("restriction:motorcar", rel.tags.get("restriction", ""))
        if (
            len(via) != 1
            or not to
            or not reason
            or "motorcar" in rel.tags.get("except", "")
        ):
            skipped += 1
            continue
        for a in frm:
            if a not in names:
                continue
            if reason.startswith("only_"):
                only[via[0], a].update(to)
            elif reason.startswith("no_"):
                for b in to:
                    forbid[via[0], a].add((b, reason))
    print(
        "graph",
        len(graph),
        len(xy),
        one_way,
        len(only),
        len(forbid),
        skipped,
        flush=True,
    )
    return (
        graph,
        xy,
        names,
        anchors,
        forbid,
        only,
        dict(
            oneway=one_way,
            forbidden=len(forbid),
            only=len(only),
            skipped=skipped,
            barriers=len(banned),
        ),
    )


def component(g, root):
    def flood(a):
        seen = {root}
        stack = [root]
        while stack:
            for node in a.get(stack.pop(), ()):
                if node not in seen:
                    seen.add(node)
                    stack.append(node)
        return seen

    rev = collections.defaultdict(list)
    for u, edges in g.items():
        for v, _, _ in edges:
            rev[v].append(u)
    return flood(rev) & flood({k: [row[0] for row in es] for k, es in g.items()})


def turn_ok(u, last, w, prev, v, block, only):
    if not last:
        return True
    if (u, last) in only and w not in only[u, last]:
        return False
    for via, rule in block.get((u, last), ()):
        if via == w and not (last == w and rule == "no_u_turn" and v != prev):
            return False
    return True


def shortest(graph, src, dest, block, only):
    # Last directed edge is part of the state. Node-only distance would lose legal detours.
    root = (src, 0, 0)
    dist = {root: 0}
    parent = {}
    queue = [(0, root)]
    targets = set(dest)
    found = {}
    while queue and targets:
        length, state = heapq.heappop(queue)
        if length != dist[state]:
            continue
        u, last, prev = state
        if u in targets:
            targets.remove(u)
            path = [state]
            cur = state
            while cur != root:
                cur = parent[cur]
                path.append(cur)
            found[u] = (length, list(reversed(path)))
        for v, cost, w in graph.get(u, ()):
            if v == prev and len(graph[u]) > 1:
                continue
            if not turn_ok(u, last, w, prev, v, block, only):
                continue
            node = (v, w, u)
            if length + cost < dist.get(node, 10**14):
                dist[node] = length + cost
                parent[node] = state
                heapq.heappush(queue, (length + cost, node))
    if targets:
        raise ValueError(f"no directed route from {src} to {targets}")
    return found


def build():
    if not PBF.exists() or PBF.stat().st_size != SIZE:
        subprocess.run(
            [
                "curl.exe",
                "-fLsS",
                "--retry",
                "2",
                "--connect-timeout",
                "20",
                "--max-time",
                "900",
                "-C",
                "-",
                URL,
                "-o",
                str(PBF),
            ],
            check=True,
        )
    if PBF.stat().st_size != SIZE:
        raise ValueError("Unexpected archive size")
    sha = hashlib.sha256(PBF.read_bytes()).hexdigest()
    previous = REPORT / "network.json"
    if previous.exists() and read(previous)["sha256"] != sha:
        raise ValueError("Unexpected archive checksum")
    sites = read(DATA / "stations.json")
    graph, xy, names, anchors, block, only, summary = extract()
    hub = min(anchors, key=lambda a: meters(xy[a], (-74.04309, 40.71941)))
    core = component(graph, hub)
    candidates = sorted(core & anchors)
    nodes = []
    access = []
    for s in sites:
        point = (s["lon"], s["lat"])
        v = min(candidates, key=lambda a: meters(point, xy[a]))
        candidates.remove(v)
        nodes.append(v)
        access.append(round(meters(point, xy[v])))
    print("snap maximum", max(access), "core", len(core), flush=True)
    routes = []
    matrix = []
    road_names = []
    used = {}
    points = []
    records = []
    for i, v in enumerate(nodes):
        results = shortest(graph, v, nodes, block, only)
        row = []
        for j, u in enumerate(nodes):
            length, path = results[u]
            waynames = []
            ids = []
            for pt, w, prev in path:
                if pt not in used:
                    used[pt] = len(points)
                    points.append(xy[pt])
                ids.append(used[pt])
                if w and (not waynames or waynames[-1] != names[w]):
                    waynames.append(names[w])
            row.append(round(length / 100))
            routes.append(ids)
            road_names.append(waynames)
            if i != j:
                direct = meters(
                    [sites[i]["lon"], sites[i]["lat"]],
                    [sites[j]["lon"], sites[j]["lat"]],
                )
                records.append(
                    [
                        sites[i]["id"],
                        sites[j]["id"],
                        round(direct * 1.25),
                        row[-1],
                        access[i],
                        access[j],
                    ]
                )
        matrix.append(row)
    count = len(records)
    summary.update(
        url=URL,
        sha256=sha,
        bounds=BOUNDS,
        nodes=len(core),
        edges=sum(v in core for x in core for v, _, _ in graph[x]),
        pairs=count,
        asymmetric=sum(
            matrix[a][b] != matrix[b][a] for a in range(len(sites)) for b in range(a)
        ),
        maxAccess=max(access),
        meanAccess=round(sum(access) / len(access), 1),
        longer=sum(r[3] > r[2] for r in records),
        avgRatio=round(sum(r[3] for r in records) / sum(r[2] for r in records), 4),
    )
    print(summary, flush=True)
    with (REPORT / "network.csv").open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["起点", "终点", "系数估算米", "道路米", "起点接驳米", "终点接驳米"]
        )
        writer.writerows(records)
    write(REPORT / "network.json", summary)
    write(
        DATA / "streets.json",
        dict(
            points=points,
            routes=routes,
            ways=road_names,
            distance=matrix,
            access=access,
            summary=summary,
            ids=[s["id"] for s in sites],
            credit="© OpenStreetMap contributors · ODbL 1.0 · Geofabrik 2025-01-01",
        ),
    )


def _worker(pipe):
    import traceback

    try:
        build()
    except Exception:
        pipe.send(traceback.format_exc())
    else:
        pipe.send(None)
    finally:
        pipe.close()


def main():
    import os

    if os.name != "nt":
        build()
        return
    # On Windows libosmium can stall at DLL unload after Python has finished.
    # Use an isolated child, signalling only after all output files are closed.
    import multiprocessing as mp

    receiver, sender = mp.Pipe(duplex=False)
    proc = mp.Process(target=_worker, args=(sender,))
    proc.start()
    sender.close()
    try:
        message = receiver.recv()
    finally:
        receiver.close()
        proc.join(timeout=3)
        if proc.is_alive():
            proc.terminate()
            proc.join(timeout=5)
            if proc.is_alive():
                raise RuntimeError("Road worker failed to exit")
        proc.close()
    if message:
        raise RuntimeError(message)


if __name__ == "__main__":
    main()
