"""Card 24: which lot goes next, in a whole wafer fab (follows card 18).
The fab: SMT2020 dataset 1 (HVLM), a public model of a fab that makes two products to stock, about 57 lots of
25 wafers released per day, routes of 343 and 583 steps, batching, setups, breakdowns and maintenance.
The question a production manager asks: if every tool picks its next lot by a different rule, do lots get out
faster (cycle time), do more get out (throughput), and does the pile in the fab (WIP) stay flat?
Simulator: PySCFabSim (MIT), commit pinned below. Every rule sits behind the keys the simulator applies first
(minimum runs, queue-time limits, least setup, hot lots); only the last key changes:
  FIFO = the lot that has waited longest at this tool, CR = smallest (time to due date / work left),
  SPT  = the lot whose step at this tool is shortest (card 18's SJF, here on every tool).
5 seeds per rule, 160 simulated days from the dataset's initial WIP, measured over days 80-160."""
import concurrent.futures as cf, hashlib, io, math, multiprocessing as mp, os, statistics as st, sys
import tarfile, urllib.request, zipfile
from pathlib import Path
from scipy import stats

HERE = Path(__file__).resolve().parent; CACHE = HERE / ".cache"
COMMIT = "0dbff6a55c30978aa7d61d4cbd42cbf550c48e9a"                       # PySCFabSim-release, 2026-08-05
SIM_URL = f"https://codeload.github.com/prosysscience/PySCFabSim-release/tar.gz/{COMMIT}"
SIM_SHA = "e6c81790af0a92dd0d42c5c9390ae091fc66d5043fc1d0d210b0e8623148ecbb"  # over simulation/*.py + LICENSE
ZIP_URL = "https://p2schedgen.fernuni-hagen.de/fileadmin/ess/uploads_p2schedgen/SMT2020/SMT2020.zip"
ZIP_SHA = "19c07bfb68cbc5838429531f27d51428155bb11baf58dc79f8caf84b09856872"
ASD = "SMT_2020 - Final/AutoSched/dataset 1/HVLM_Model/"
SIM, DATA = CACHE / "pyscfabsim", CACHE / "SMT2020_HVLM"
FILES = ("attach downcal fromto order part pmcal route_3 route_4 setup setupgrp tool WIP".replace(" ", ".txt ") + ".txt perf.rep part.rep").split()
DAY, START, END, SEEDS, RULES = 86400, 80, 160, range(5), ("FIFO", "CR", "SPT")

def sim_hash(root):
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix in (".py", "") and "__pycache__" not in p.parts:
            h.update(str(p.relative_to(root)).encode()); h.update(p.read_bytes())
    return h.hexdigest()

def fetch():                          # simulator code and data, downloaded once into .cache/
    if not SIM.exists():
        raw = urllib.request.urlopen(SIM_URL, timeout=120).read()
        with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
            for m in tar.getmembers():
                rel = m.name.split("/", 1)[-1]
                if m.isfile() and (rel == "LICENSE" or (rel.startswith("simulation/") and rel.endswith(".py"))):
                    (SIM / rel).parent.mkdir(parents=True, exist_ok=True); (SIM / rel).write_bytes(tar.extractfile(m).read())
    assert sim_hash(SIM) == SIM_SHA, "PySCFabSim files differ from the pinned commit"
    if not DATA.exists():
        zpath = CACHE / "SMT2020.zip"
        if not zpath.exists():        # 110 MB; written under another name first, so a broken download is not kept
            urllib.request.urlretrieve(ZIP_URL, zpath.with_suffix(".part")); zpath.with_suffix(".part").rename(zpath)
        assert hashlib.sha256(zpath.read_bytes()).hexdigest() == ZIP_SHA, "SMT2020.zip changed at the source"
        DATA.mkdir(parents=True)
        with zipfile.ZipFile(zpath) as z:
            for n in z.namelist():
                name = n.rsplit("/", 1)[-1]
                if n.startswith(ASD) and name in FILES:   # named as in the simulator's own copy (tool.txt.1l)
                    (DATA / (name + ".1l" if name == "tool.txt" else name)).write_text(convert(name, z.read(n).decode("utf-16")))
        zpath.unlink()

def convert(name, text):              # the original is UTF-16 for AutoSched; the simulator reads one row per record
    rows = [r for r in text.replace("\r\n", "\n").split("\n") if r.strip("\t ")]
    if name == "tool.txt":            # a tool family's later ranking rules sit on rows of their own: join them
        out = []
        for r in rows:
            c = r.split("\t")
            if c[0] or not out: out.append(c)
            else: out[-1][3] += ";" + c[3]
        rows = ["\t".join(c) for c in out]
    if name == "order.txt": rows = [r.replace("SuperHotLot\t", "SuperHotLot_3\t") for r in rows]
    if name == "WIP.txt": rows = [r for r in rows if not r.startswith("Init_Lot_3_1\t")]   # as in the simulator's copy
    return "\n".join(rows) + "\n"

def run(job):                         # one simulation in its own process; returns what the fab did in days 80-160
    rule, seed = job
    sys.path.insert(0, str(SIM))
    from simulation.dispatching.dispatcher import Dispatchers, dispatcher_map
    from simulation.file_instance import FileInstance
    from simulation.greedy import get_lots_to_dispatch_by_machine
    from simulation.randomizer import Randomizer
    from simulation.read import read_all
    def spt(lot, time, machine=None, setups=None):
        k = Dispatchers.fifo_ptuple_for_lot(lot, time, machine, setups)
        lot.ptuple = k[:4] + (lot.actual_step.processing_time.avg(),) + k[4:]; return lot.ptuple
    pick = {"FIFO": dispatcher_map["fifo"], "CR": dispatcher_map["cr"], "SPT": spt}[rule]
    files = read_all(str(DATA))
    Randomizer().random.seed(seed)
    fab = FileInstance(files, END * DAY, True, [])
    while not fab.done:
        if fab.next_decision_point() or fab.current_time > END * DAY: break
        machine, lots = get_lots_to_dispatch_by_machine(fab, pick)
        if lots is None: fab.usable_machines.remove(machine)
        else: fab.dispatch(machine, lots)
    a, b = START * DAY, END * DAY
    stay = [(max(l.release_at, 0), l.done_at if l.done_at is not None else math.inf, l) for l in fab.done_lots + fab.active_lots]
    out = [(s, e, l) for s, e, l in stay if a <= e < b]
    ct = lambda part: st.mean((e - l.release_at) / DAY for s, e, l in out if l.part_name == part and l.release_at >= 0)
    return {"TH lots/day": len(out) / (END - START), "CT part_3 d": ct("part_3"), "CT part_4 d": ct("part_4"),
            "WIP lots": sum(max(0, min(e, b) - max(s, a)) for s, e, _ in stay) / (b - a),
            "WIP rise d80-160": sum(s <= b < e for s, e, _ in stay) - sum(s <= a < e for s, e, _ in stay),
            "on time %": 100 * sum(e <= l.deadline_at for s, e, l in out) / len(out),
            "CT all d": st.mean((e - s) / DAY for s, e, _ in out), "initial WIP lots done": sum(l.release_at < 0 for _, _, l in out)}

def ci(x):                            # mean and 95 % t half-width over the seeds
    return st.mean(x), stats.t.ppf(0.975, len(x) - 1) * st.stdev(x) / math.sqrt(len(x))

def reference():                      # the SMT2020 authors' AutoSched AP run (FCFS), 3 years after a 1-year warm-up
    get = lambda f: [r.split("\t") for r in (DATA / f).read_text().split("\n") if r.startswith("Period_3")]
    hours = lambda s: sum(float(x) / 60 ** i for i, x in enumerate(s.split(":"))) / 24
    perf, part = get("perf.rep")[0], {r[2]: r for r in get("part.rep")}   # lots completed over 1095 days (2019-2021)
    return {"TH lots/day": float(perf[3]) / 1095, "CT part_3 d": hours(part["part_3"][6]), "CT part_4 d": hours(part["part_4"][6]),
            "WIP lots": float(perf[12]), "on time %": float(perf[9]), "CT all d": hours(perf[5])}

if __name__ == "__main__":
    fetch(); os.environ["PYTHONHASHSEED"] = "0"
    jobs = [(r, s) for r in RULES for s in SEEDS]
    with cf.ProcessPoolExecutor(min(len(jobs), os.cpu_count()), mp_context=mp.get_context("spawn"), max_tasks_per_child=1) as ex:
        res = dict(zip(jobs, ex.map(run, jobs)))
    keys = [k for k in res[jobs[0]] if k not in ("CT all d", "initial WIP lots done")]
    print(f"SMT2020 HVLM in PySCFabSim {COMMIT[:7]}, {len(SEEDS)} seeds per rule, days {START}-{END}; mean +- 95 % half-width")
    print(f"{'':18s}" + "".join(f"{r:>18s}" for r in RULES) + f"{'SMT2020 ref':>13s}")
    ref = reference()
    for k in keys:
        row = "".join("{:10.2f} +-{:5.2f}".format(*ci([res[r, s][k] for s in SEEDS])) for r in RULES)
        print(f"{k:18s}{row}{ref[k]:13.2f}" if k in ref else f"{k:18s}{row}{'-':>13s}")
    for r in RULES:
        th, ctd, wip = (st.mean(res[r, s][k] for s in SEEDS) for k in ("TH lots/day", "CT all d", "WIP lots"))
        print(f"Little {r:4s}: TH x CT = {th:.2f} x {ctd:.2f} = {th * ctd:.1f} lots, WIP measured {wip:.1f} ({100 * (th * ctd / wip - 1):+.1f} %)")
    print(f"Little ref : TH x CT = {ref['TH lots/day']:.2f} x {ref['CT all d']:.2f} = {ref['TH lots/day'] * ref['CT all d']:.1f} lots,"
          f" WIP reported {ref['WIP lots']:.1f}")
    print("initial-WIP lots finishing in days 80-160 (all runs):", sum(v["initial WIP lots done"] for v in res.values()))
    for r in RULES[1:]:
        for k in keys:
            m, h = ci([res[r, s][k] - res["FIFO", s][k] for s in SEEDS])
            verdict = "differs" if abs(m) > h else "no distinguishable difference"
            print(f"{r} - FIFO, {k:16s}: {m:+8.2f} +- {h:5.2f}  {verdict}")
