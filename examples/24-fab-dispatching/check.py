"""Independent checks for card 24 (output in check_output.txt). Run after model.py, in the same environment:
    unset VIRTUAL_ENV; uv run --python 3.12 --with-requirements requirements.txt python check.py
1. The converted SMT2020 files against the copy PySCFabSim ships (same records?).
2. One lot alone through a whole route, every random part switched off, against a hand sum read with csv.
3. The SMT2020 reference run checked on itself: Little's law, and cycle time / x-factor against the hand sum.
4. A fresh replicate (seeds 5-9): are the verdicts of model.py the same?"""
import concurrent.futures as cf, csv, io, math, multiprocessing as mp, os, statistics as st, sys, tarfile, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE))
import model

def records(folder, name):           # the simulator's own reader; empty and missing cells count as the same
    from simulation.read import read_txt
    return [{k: v for k, v in d.items() if v not in ("", None)} for d in read_txt(str(folder / name))]

def check_copy():
    ship = model.CACHE / "shipped"
    if not ship.exists():
        raw = urllib.request.urlopen(model.SIM_URL, timeout=120).read()
        with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
            for m in tar.getmembers():
                rel = m.name.split("/", 1)[-1]
                if m.isfile() and rel.startswith("datasets/SMT2020_HVLM/"):
                    (ship / Path(rel).name).parent.mkdir(parents=True, exist_ok=True)
                    (ship / Path(rel).name).write_bytes(tar.extractfile(m).read())
    names = sorted(p.name for p in ship.iterdir())
    same_bytes = [n for n in names if (ship / n).read_bytes() == (model.DATA / n).read_bytes()]
    same_records = [n for n in names if records(ship, n) == records(model.DATA, n)]
    print(f"1. shipped copy: {len(names)} files; identical bytes {len(same_bytes)}, identical records {len(same_records)}")
    for n in names:
        if n not in same_records: print("   records differ:", n)

def rows(name):                       # plain csv, not the simulator's reader
    with open(model.DATA / name, newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))

UNIT = {"sec": 1, "s": 1, "min": 60, "hr": 3600, "day": 86400, "": 1}   # as the simulator reads units

def hand(route, weighted=False):     # seconds: processing + load + unload at every step, transport between steps
    tools = {r["STNFAM"]: r for r in rows("tool.txt.1l")}
    moves = {(r["FROMLOC"], r["TOLOC"]): float(r["DTIME"]) * UNIT[r["DUNITS"]] for r in rows("fromto.txt")}
    total, steps, first = 0.0, rows(route), []
    for r in steps:
        p = float(r["PTIME"]) * UNIT[r["PTUNITS"]]
        if r["PartInterval"]: p += float(r["PartInterval"]) * UNIT[r["PartIntUnits"]] * 24   # 25 wafers, cascading
        elif r["PTPER"] == "per_piece": p *= 25
        t = tools[r["STNFAM"]]
        lu = float(t["LTIME"] or 0) * UNIT[t["LTUNITS"]] + float(t["ULTIME"] or 0) * UNIT[t["ULTUNITS"]]
        w = float(r["StepPercent"]) / 100 if weighted and r["StepPercent"] else 1.0
        total += w * p if weighted else p + lu
        if len(first) < 3: first.append((r["DESC"], r["PTPER"], r["PTIME"], r["PTUNITS"], r["PartInterval"], p / 60, lu / 60))
    locs = [tools[r["STNFAM"]]["STNFAMLOC"] for r in steps]   # a move costs time only between places in fromto.txt
    move = sum(moves.get(ab, 0.0) for ab in zip(locs, locs[1:]))
    return (total if weighted else total + move), len(steps), first, move / 60

def single_lot(part):
    sys.path.insert(0, str(model.SIM))
    from simulation import dataset_preprocess as dp
    from simulation.dispatching.dispatcher import dispatcher_map
    from simulation.file_instance import FileInstance
    from simulation.greedy import get_lots_to_dispatch_by_machine
    from simulation.read import read_all
    files = read_all(str(model.DATA), [dp.RemoveBreakdowns(), dp.RemovePreventiveMaintenance(), dp.RemoveWIP(),
                                       dp.RemoveRework(), dp.RemoveSampling()])
    for k in [k for k in files if k.startswith("route")]:
        for d in files[k]:            # fixed times (uniform with zero width), no setups, no batches
            d.update(PTIME2=0, SETUP="", STIME="", BATCHMN="", BATCHMX="")
    for d in files["fromto.txt"]: d["DTIME2"] = 0
    order = dict(next(o for o in files["order.txt"] if o["PART"] == part), REPEAT=10 ** 7, **{"RPT#": 2})
    files["order.txt"] = [order]      # a second lot far in the future keeps the event list alive
    fab = FileInstance(files, 10 ** 12, True, [])
    while not fab.done_lots:
        fab.next_decision_point()
        machine, lots = get_lots_to_dispatch_by_machine(fab, dispatcher_map["fifo"])
        if lots is None: fab.usable_machines.remove(machine)
        else: fab.dispatch(machine, lots)
    return fab.done_lots[0].done_at

def check_single():
    for part, route in (("part_4", "route_4.txt"), ("part_3", "route_3.txt")):
        sim = single_lot(part); h, n, first, move = hand(route)
        print(f"2. {part}: one lot, {n} steps: simulator {sim / 3600:.4f} h, hand sum {h / 3600:.4f} h"
              f" (of which moves {move:.1f} min), difference {sim - h:.6f} sec")
        if part == "part_4":
            for f in first: print("   first steps:", f)

def check_reference():
    ref = model.reference()
    print(f"3. reference Little: {ref['TH lots/day']:.3f} lots/day x {ref['CT all d']:.3f} d = "
          f"{ref['TH lots/day'] * ref['CT all d']:.1f} lots; reported WIP {ref['WIP lots']:.2f}")
    part = {r.split("\t")[2]: r.split("\t") for r in (model.DATA / "part.rep").read_text().split("\n") if r.startswith("Period_3")}
    for p, route in (("part_3", "route_3.txt"), ("part_4", "route_4.txt")):
        rpt = hand(route, weighted=True)[0] / 3600; ct = ref[f"CT {p} d"] * 24; x = float(part[p][14])
        print(f"   {p}: reference CT {ct:.1f} h / x-factor {x:.2f} = {ct / x:.1f} h; hand sum of processing,"
              f" weighted by sampling share, {rpt:.1f} h")

def check_replicate():
    jobs = [(r, s) for r in model.RULES for s in range(5, 10)]
    os.environ["PYTHONHASHSEED"] = "0"
    with cf.ProcessPoolExecutor(min(len(jobs), os.cpu_count()), mp_context=mp.get_context("spawn"), max_tasks_per_child=1) as ex:
        res = dict(zip(jobs, ex.map(model.run, jobs)))
    print("4. replicate, seeds 5-9 (mean +- 95 % half-width):")
    for k in ("TH lots/day", "CT part_3 d", "CT part_4 d", "WIP lots", "WIP rise d80-160", "on time %"):
        print(f"   {k:16s}" + "".join("  {} {:.2f} +- {:.2f}".format(r, *model.ci([res[r, s][k] for s in range(5, 10)])) for r in model.RULES))
        for r in model.RULES[1:]:
            m, h = model.ci([res[r, s][k] - res["FIFO", s][k] for s in range(5, 10)])
            print(f"      {r} - FIFO {m:+.2f} +- {h:.2f} {'differs' if abs(m) > h else 'no distinguishable difference'}")
    print("   initial-WIP lots finishing in days 80-160:", sum(v["initial WIP lots done"] for v in res.values()))

if __name__ == "__main__":
    model.fetch(); sys.path.insert(0, str(model.SIM))
    check_copy(); check_single(); check_reference(); check_replicate()
