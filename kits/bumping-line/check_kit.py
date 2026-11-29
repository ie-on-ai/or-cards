#!/usr/bin/env python3
"""Check the synthetic bumping-line kit (line.json) and print a short summary.

    python3 kits/bumping-line/check_kit.py            # checks the line.json next to this file
    python3 kits/bumping-line/check_kit.py other.json

The check needs only the Python standard library. It fails (exit status 1) when:
- a number has no unit (its key must end in a unit from the kit's "units" table, or be one of the dimensionless keys);
- a number is zero or negative, a count is not a whole number, a share is outside (0, 1], or the shares do not add to 1;
- a number has no "source" in its own object or an enclosing one, or a "source", "*_source" or "*_rule" entry is
  neither "assumed" nor a key of the kit's "sources" table;
- a route names an unknown operation, an operation an unknown tool group, a product an unknown route;
- a q-time window names an unknown operation, its "from" and "to" never follow each other directly in a route, its
  rework step is unknown, or its WIP cap exceeds the safety WIP of US 6,647,307 Eq. (1), SW = lambda(a2) x QT.
The summary gives each tool group's utilisation at the kit's start rate; the largest is the bottleneck.
Examples import `load`, `validate` and `utilisation` from here (see README.md).
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DIMENSIONLESS = {"version", "share", "cv", "tools", "share_of_visits"}
WHOLE = {"tools", "batch_max_lots", "wip_cap_lots", "lot_size_wafers", "version"}
CONSEQUENCES = {"rework", "scrap"}
PM_EVERY = ("every_wafers", "every_h", "every_kWh")


def load(path=None):
    return json.loads(Path(path or HERE / "line.json").read_text(encoding="utf-8"))


def _numbers(node, where=""):
    """Every numeric leaf as (path, key, value, the dict holding it)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, bool):
                continue
            if isinstance(v, (int, float)):
                yield f"{where}.{k}", k, v, node
            else:
                yield from _numbers(v, f"{where}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _numbers(v, f"{where}[{i}]")


def _refs(node, where=""):
    """Every source reference (a key ending in "_source" or "_rule") as (path, key, value)."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k.endswith("_source") or k.endswith("_rule"):
                yield f"{where}.{k}", k, v
            elif isinstance(v, (dict, list)):
                yield from _refs(v, f"{where}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _refs(v, f"{where}[{i}]")


def _unit(key, units):
    hits = [u for u in units if key.endswith("_" + u)]
    return max(hits, key=len) if hits else None


def _owner_source(kit, path):
    """The "source" of the nearest object on the path that has one (an operation's time takes its operation's)."""
    node, best = kit, kit.get("source")
    for part in path.replace("[", ".[").strip(".").split(".")[:-1]:
        node = node[int(part[1:-1])] if part.startswith("[") else node[part]
        if isinstance(node, dict) and "source" in node:
            best = node["source"]
    return best


def mean_time(kit, op):
    return kit["operations"][op]["time"]["mean_min"]


def visits(kit):
    """Per tool group: mean visits per started lot, and mean minutes of tool time per started lot (a batch run of
    the group's maximum size counts once per batch, so full batches are assumed)."""
    groups = {g["id"]: g for g in kit["tool_groups"]}
    v, t = {g: 0.0 for g in groups}, {g: 0.0 for g in groups}
    for p in kit["products"]:
        for op in kit["routes"][p["route"]]:
            g = kit["operations"][op]["tool_group"]
            v[g] += p["share"]
            t[g] += p["share"] * mean_time(kit, op) / groups[g]["batch_max_lots"]
    return v, t


def availability(group):
    a = group["availability"]
    return a["mtbf_h"] / (a["mtbf_h"] + a["mttr_h"])


def utilisation(kit, rate=None):
    """Per tool group: (utilisation, processing, setup and PM minutes per day) at `rate` lots per day.
    Utilisation = (processing + setup + PM minutes) / (tools x 1440 x MTBF / (MTBF + MTTR)). Re-work from q-time
    violations and partial batches are not counted, so the figures are lower bounds."""
    rate = kit["line"]["start_rate_lots_per_day"] if rate is None else rate
    wafers = kit["line"]["lot_size_wafers"]
    v, t = visits(kit)
    out = {}
    for g in kit["tool_groups"]:
        gid = g["id"]
        proc = rate * t[gid]
        setup = rate * v[gid] * g["setup"]["share_of_visits"] * g["setup"]["time_min"] if g["setup"] else 0.0
        pm = 0.0
        for item in g["pm"]:
            if "every_wafers" in item:
                pm += rate * v[gid] * wafers / item["every_wafers"] * item["duration_min"]
            elif "every_kWh" in item:
                pm += rate * v[gid] * wafers * item["use_kWh_per_wafer"] / item["every_kWh"] * item["duration_min"]
            else:
                pm += g["tools"] * 24 / item["every_h"] * item["duration_min"]
        cap = g["tools"] * 1440 * availability(g)
        out[gid] = ((proc + setup + pm) / cap, proc, setup, pm)
    return out


def safety_wip(kit, window):
    """US 6,647,307 Eq. (1): SW(a1, a2) = lambda(a2) x QT(a1, a2), lambda = the to-group's nominal lots per minute
    (tools / visit-weighted mean time of the window's to-operations)."""
    groups = {g["id"]: g for g in kit["tool_groups"]}
    tg = {kit["operations"][op]["tool_group"] for op in window["to"]}
    if len(tg) != 1:
        return None
    g = groups[tg.pop()]
    w = tot = 0.0
    for p in kit["products"]:
        route = kit["routes"][p["route"]]
        for a, b in zip(route, route[1:]):
            if a in window["from"] and b in window["to"]:
                w += p["share"]
                tot += p["share"] * mean_time(kit, b)
    return g["tools"] / (tot / w) * window["max_wait_min"] if w else None


def validate(kit):
    problems = []
    units = set(kit.get("units", {}))
    sources = set(kit.get("sources", {}))
    for path, key, value, holder in _numbers({k: v for k, v in kit.items() if k not in ("units", "sources", "version")}):
        if key not in DIMENSIONLESS and _unit(key, units) is None:
            problems.append(f"{path}: no unit (key must end in one of {sorted(units)})")
        if not value > 0:
            problems.append(f"{path}: {value} is not positive")
        if key in WHOLE and value != int(value):
            problems.append(f"{path}: {value} is not a whole number")
        if key in ("share", "share_of_visits") and value > 1:
            problems.append(f"{path}: share {value} above 1")
        src = _owner_source(kit, path)
        if src is None:
            problems.append(f"{path}: no source")
        elif src != "assumed" and src not in sources:
            problems.append(f"{path}: source {src!r} not in the sources table")
    for path, key, value in _refs(kit):
        if value not in ({"assumed"} | sources):
            problems.append(f"{path}: {key} {value!r} is neither 'assumed' nor in the sources table")

    shares = sum(p["share"] for p in kit["products"])
    if not math.isclose(shares, 1.0, abs_tol=1e-9):
        problems.append(f"product shares add to {shares}, not 1")
    groups = {g["id"]: g for g in kit["tool_groups"]}
    if len(groups) != len(kit["tool_groups"]):
        problems.append("duplicate tool group id")
    for g in kit["tool_groups"]:
        for item in g["pm"]:
            every = [k for k in PM_EVERY if k in item]
            if len(every) != 1:
                problems.append(f"{g['id']} PM {item.get('name')}: needs exactly one of {PM_EVERY}")
                continue
            unit = every[0][len("every_"):]
            early = item.get(f"early_window_{unit}")
            if early is not None and early >= item[every[0]]:
                problems.append(f"{g['id']} PM {item['name']}: early window {early} not below the interval")
            if unit == "kWh" and "use_kWh_per_wafer" not in item:
                problems.append(f"{g['id']} PM {item['name']}: counted in kWh but no use_kWh_per_wafer")
    for op, spec in kit["operations"].items():
        if spec["tool_group"] not in groups:
            problems.append(f"operation {op}: unknown tool group {spec['tool_group']}")
        if spec["time"].get("dist") not in ("gamma", "fixed"):
            problems.append(f"operation {op}: unknown distribution {spec['time'].get('dist')}")
    for name, route in kit["routes"].items():
        problems += [f"route {name}: unknown operation {op}" for op in route if op not in kit["operations"]]
    for p in kit["products"]:
        if p["route"] not in kit["routes"]:
            problems.append(f"product {p['id']}: unknown route {p['route']}")
    pairs = {(a, b) for r in kit["routes"].values() for a, b in zip(r, r[1:])}
    for w in kit.get("qtime_windows", []):
        wid = w.get("id")
        for op in w["from"] + w["to"]:
            if op not in kit["operations"]:
                problems.append(f"window {wid}: unknown operation {op}")
        for b in w["to"]:
            if not any((a, b) in pairs for a in w["from"]):
                problems.append(f"window {wid}: no route goes directly from {w['from']} to {b}")
        for a in w["from"]:
            if not any((a, b) in pairs for b in w["to"]):
                problems.append(f"window {wid}: no route goes directly from {a} to {w['to']}")
        if w["on_violation"] not in CONSEQUENCES:
            problems.append(f"window {wid}: consequence {w['on_violation']} not in {sorted(CONSEQUENCES)}")
        if w["on_violation"] == "rework" and w["redo_op"] != "from" and w["redo_op"] not in kit["operations"]:
            problems.append(f"window {wid}: unknown rework operation {w['redo_op']}")
        if "wip_cap_lots" in w:
            sw = safety_wip(kit, w)
            if w.get("wip_cap_rule") not in sources:
                problems.append(f"window {wid}: WIP cap rule {w.get('wip_cap_rule')!r} not in the sources table")
            if sw is None or w["wip_cap_lots"] > math.floor(sw + 1e-9):
                problems.append(f"window {wid}: WIP cap {w['wip_cap_lots']} above the safety WIP {sw}")
    return problems


def summary(kit):
    line = kit["line"]
    rate = line["start_rate_lots_per_day"]
    v, _ = visits(kit)
    print(f"kit {kit['kit']} v{kit['version']}: {len(kit['products'])} products, {len(kit['tool_groups'])} tool groups, "
          f"{sum(g['tools'] for g in kit['tool_groups'])} tools, {len(kit['operations'])} operations, "
          f"{len(kit['qtime_windows'])} q-time windows; lot {line['lot_size_wafers']} wafers, start rate {rate} lots/day")
    for p in kit["products"]:
        print(f"  product {p['id']:5s} share {p['share']:.2f}, route of {len(kit['routes'][p['route']])} steps: {p['name']}")
    u = utilisation(kit)
    print("tool group  tools  visits/lot  utilisation  (processing + setup + PM min/day)")
    for g in kit["tool_groups"]:
        uu, proc, setup, pm = u[g["id"]]
        print(f"  {g['id']:4s}      {g['tools']}     {v[g['id']]:.1f}        {100 * uu:5.1f} %    "
              f"({proc:.0f} + {setup:.0f} + {pm:.0f})")
    top = max(u, key=lambda k: u[k][0])
    print(f"bottleneck at {rate} lots/day: {top} ({100 * u[top][0]:.1f} %)")
    for w in kit["qtime_windows"]:
        cap = ""
        if "wip_cap_lots" in w:
            cap = f", WIP cap {w['wip_cap_lots']} lots (safety WIP by Eq. (1) {safety_wip(kit, w):.1f})"
        print(f"  q-time {w['id']}: {'/'.join(w['from'])} -> {'/'.join(w['to'])} within {w['max_wait_min'] / 60:g} h, "
              f"else {w['on_violation']}{cap}")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    kit = load(argv[0] if argv else None)
    problems = validate(kit)
    if problems:
        print("FAIL")
        for p in problems:
            print("  " + p)
        return 1
    summary(kit)
    print("PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
