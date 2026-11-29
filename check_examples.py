#!/usr/bin/env python3
"""Re-run the OR track's examples and compare each result with its stored output.

    python3 check_examples.py                  # every example
    python3 check_examples.py --only 04 --only 09
    python3 check_examples.py --structure-only # files and run scripts, no runs
    python3 check_examples.py --rust           # also the Rust examples in rust/ (needs cargo)

This release has 26 examples (`CARDS`), `examples/00-<name>/` to `examples/25-<name>/`, numbered without gaps, and one summary
per card, `summaries/<NN>.md`; the checker first checks that numbering. For each example it then checks the folder
(files present, `run.sh` changes into its own folder, the card's summary exists), runs `bash run.sh` (needs `uv`: each
run builds a throwaway environment from the pinned `requirements.txt`), and compares the numbers in what it printed
with the numbers in `output.txt`. Timings are ignored, since they change from run to run. Exit status 0 means every
example passed; 1 means at least one failed or timed out. A package update that changes an answer shows up here.

With `--rust` it also runs each Rust counterpart `rust/examples/cardNN.rs` (`cargo run --release --example cardNN`
in `rust/`) and compares its numbers with `rust/output-cardNN.txt` in the same way. `--only` selects Rust examples by
the folder name of their card.

The report line of each example also carries its wall time and peak memory (the largest resident set of any process
the run started, measured by a small wrapper around `run.sh`, so child processes count and the checker does not). These
two figures appear in the checker's report only, never in an example's own output. Examples run strictly one at a time,
one after the other and never in parallel: a run can use hundreds of MB, and parallel runs add up.
"""
import argparse
import json
import math
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIRED = ("model.py", "run.sh", "output.txt", "VERIFY.md", "requirements.txt")
CARDS = 26          # card 0 (prologue) and cards 1-25; card 26 is not in this release yet
_FOLDER = re.compile(r"(\d{2})-[a-z0-9]+(?:-[a-z0-9]+)*")


def card_number(example: Path) -> str:
    """The two-digit card number of an example folder, `14-network-flow-model` -> `14`."""
    return example.name[:2]


def summary_path(example: Path, summaries: Path) -> Path:
    """The card's summary: `summaries/<NN>.md`."""
    return summaries / f"{card_number(example)}.md"


def numbering(examples: Path, summaries: Path, cards: int = CARDS) -> list[str]:
    """The track's numbering: folders `00-<name>` .. `<cards-1>-<name>`, one per number, and one summary per card."""
    problems, seen = [], {}
    for p in sorted(examples.iterdir()):
        if not p.is_dir():
            continue
        if not _FOLDER.fullmatch(p.name):
            problems.append(f"examples/{p.name}: not named <NN>-<name>")
            continue
        seen.setdefault(int(p.name[:2]), []).append(p.name)
    for n, names in sorted(seen.items()):
        if len(names) > 1:
            problems.append(f"card {n:02d} has {len(names)} folders: {', '.join(names)}")
    missing = [f"{n:02d}" for n in range(cards) if n not in seen]
    if missing:
        problems.append(f"no example folder for card {', '.join(missing)}")
    extra = [f"{n:02d}" for n in sorted(seen) if n >= cards]
    if extra:
        problems.append(f"example folder beyond card {cards - 1:02d}: {', '.join(extra)}")
    if summaries.is_dir():
        orphans = [p.name for p in sorted(summaries.glob("*.md")) if not p.stem.isdigit() or int(p.stem) not in seen]
        if orphans:
            problems.append(f"summaries without an example folder: {', '.join(orphans)}")
    return problems

# Notebooks that do not yet have a `$$` formulation block, with the reason. Only cards not yet converted may be listed;
# converting a card means deleting its line here.
NO_MATH_YET = {}


def notebooks_without_math(examples: Path, exempt: dict = NO_MATH_YET) -> list[str]:
    """Example folders whose notebook.py has no `$$` block and no exemption (with a reason)."""
    missing = []
    for source in sorted(examples.glob("*/notebook.py")):
        name = source.parent.name
        if "$$" not in source.read_text(encoding="utf-8") and not exempt.get(name):
            missing.append(name)
    return missing


def maxrss_bytes(value: int, platform: str = sys.platform) -> int:
    """`ru_maxrss` in bytes: macOS reports bytes, Linux reports KiB."""
    return value if platform == "darwin" else value * 1024


def figures(seconds: float, peak_bytes: int) -> str:
    """The report's wall time and peak memory, e.g. `3 s, 142 MB` (MB = 10^6 bytes)."""
    return f"{seconds:.0f} s, {peak_bytes / 1e6:.0f} MB"


# Runs a command and writes the largest resident set of its process tree to a file: RUSAGE_CHILDREN of a fresh wrapper
# covers only the command, so the figure is per example (in the checker itself it would be a running maximum).
_WRAPPER = (
    "import json, resource, subprocess, sys\n"
    "code = subprocess.run(sys.argv[2:]).returncode\n"
    "open(sys.argv[1], 'w').write(json.dumps(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss))\n"
    "sys.exit(code)\n")


def run_measured(command: list, timeout: int, cwd=None) -> tuple[int, str, float, int]:
    """Run a command: (exit status or 124 on timeout, stdout, wall seconds, peak memory in bytes; 0 if unknown)."""
    start = time.time()
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "rss"
        proc = subprocess.Popen([sys.executable, "-c", _WRAPPER, str(report), *command], cwd=cwd,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
        try:
            out, _ = proc.communicate(timeout=timeout)
            code = proc.returncode
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.communicate()
            return 124, "", time.time() - start, 0
        peak = maxrss_bytes(json.loads(report.read_text())) if report.is_file() else 0
    return code, out, time.time() - start, peak

# What counts as a timing, and is dropped before comparing: `'secs': 0.0048`, `time=0.01s`, `wall 3.2`,
# a parenthesised duration `(1.0 ms)`, a number followed by ms or s as its own word (`12 s`, `0.4 ms`), and the ratio
# of two timings that card 0 prints (`5.7x vs prev`).
_TIMINGS = [
    re.compile(r"'secs'\s*:\s*[-+0-9.eE]+"),
    re.compile(r"(?<![0-9A-Za-z.])[0-9.]+x\s+vs\s+prev\b"),
    re.compile(r"\b(?:time|wall|elapsed)\s*[=:]?\s*[0-9.]+\s*(?:ms|s)?\b", re.IGNORECASE),
    re.compile(r"\(\s*[0-9.]+\s*(?:ms|s)\s*\)"),
    re.compile(r"(?<![0-9A-Za-z.])[0-9.]+\s?(?:ms|s)\b"),
]
_NUMBER = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][-+]?\d+)?")


def numbers(text: str) -> list[float]:
    """The numbers in `text`, with timings removed first."""
    for pattern in _TIMINGS:
        text = pattern.sub(" ", text)
    return [float(m) for m in _NUMBER.findall(text)]


def compare(got: str, stored: str, rtol: float = 1e-9) -> list[str]:
    """Differences between two outputs as short messages; an empty list means the same numbers."""
    a, b = numbers(got), numbers(stored)
    problems = []
    if len(a) != len(b):
        problems.append(f"{len(a)} numbers printed, {len(b)} stored")
    for i, (x, y) in enumerate(zip(a, b)):
        if not math.isclose(x, y, rel_tol=rtol, abs_tol=1e-12):
            problems.append(f"number {i + 1}: printed {x:g}, stored {y:g}")
            if len(problems) >= 5:
                problems.append("...")
                break
    return problems


def structure(example: Path, summaries: Path) -> list[str]:
    """Missing files, a run script that does not change into its own folder, a missing summary."""
    problems = [f"{name} missing" for name in REQUIRED if not (example / name).is_file()]
    script = example / "run.sh"
    if script.is_file() and 'cd "$(dirname "$0")"' not in script.read_text(encoding="utf-8"):
        problems.append('run.sh does not start with cd "$(dirname "$0")", so it only works from its own folder')
    if not summary_path(example, summaries).is_file():
        problems.append(f"summary {card_number(example)}.md missing in summaries/")
    return problems


# Lines a solver prints about itself (version banners): their numbers are not results.
_BANNERS = re.compile(r"^(Running HiGHS|Includes third-party|HiGHS version).*$", re.MULTILINE)


def output_text(notebook: dict) -> str:
    """All printed output of a notebook's code cells (streams and results), banners removed."""
    parts = []
    for cell in notebook.get("cells", []):
        if cell.get("cell_type") != "code":
            continue
        for out in cell.get("outputs", []):
            if out.get("output_type") == "stream":
                parts.append("".join(out.get("text", [])))
            elif "data" in out and "text/plain" in out["data"]:
                parts.append("".join(out["data"]["text/plain"]))
    return _BANNERS.sub("", "\n".join(parts))


def figures_outside(output: str, summary: str) -> list[float]:
    """Numbers printed by a notebook that the summary does not contain. A card may only state figures that
    are in its summary, so the notebook that goes with it may not show any other."""
    allowed = {round(x, 6) for x in numbers(summary)}
    outside = []
    for x in numbers(output):
        if round(x, 6) not in allowed and x not in outside:
            outside.append(x)
    return outside


def notebook_problems(example: Path, summaries: Path, timeout: int, execute: bool = True, measure: list = None) -> list[str]:
    """Problems with an example's notebook: it must run from the pinned requirements, print the same numbers as
    the stored copy, and print no number that is missing from the summary. No notebook.py means none.
    If `measure` is a list, the notebook run's (seconds, peak bytes) is appended to it."""
    source = example / "notebook.py"
    if not source.is_file():
        return []
    stored_path = example / "notebook.ipynb"
    if not stored_path.is_file():
        return ["notebook.ipynb missing next to notebook.py"]
    stored = json.loads(stored_path.read_text(encoding="utf-8"))
    problems = []
    summary = summary_path(example, summaries)
    if summary.is_file():
        outside = figures_outside(output_text(stored), summary.read_text(encoding="utf-8"))
        if outside:
            problems.append("stored notebook prints numbers not in the summary: " + ", ".join(f"{x:g}" for x in outside[:6]))
    if execute:
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "notebook.ipynb"
            command = ["uv", "run", "--python", "3.12", "--with-requirements", "requirements.txt", "--with", "jupytext",
                       "--with", "nbconvert", "--with", "ipykernel", "--with", "nbformat", "jupytext", "--to", "ipynb",
                       "--execute", "notebook.py", "-o", str(target)]
            code, _, seconds, peak = run_measured(command, timeout, cwd=example)
            if measure is not None:
                measure.append((seconds, peak))
            if code == 124:
                return problems + [f"notebook timed out after {timeout} s"]
            if code != 0 or not target.is_file():
                return problems + [f"notebook run failed (status {code})"]
            fresh = json.loads(target.read_text(encoding="utf-8"))
            problems += [f"notebook {m}" for m in compare(output_text(fresh), output_text(stored))]
    return problems


def run_example(example: Path, timeout: int) -> tuple[int, str, float, int]:
    return run_measured(["bash", str(example / "run.sh")], timeout)


def rust_examples(rust: Path) -> list[str]:
    """The Rust examples, `rust/examples/cardNN.rs` -> `cardNN`, sorted."""
    return sorted(p.stem for p in (rust / "examples").glob("card[0-9][0-9].rs"))


def rust_structure(rust: Path, examples: Path) -> list[str]:
    """Each Rust example has its stored output and belongs to an example folder of the same card."""
    numbers = {card_number(p) for p in examples.iterdir() if p.is_dir()}
    problems = []
    for name in rust_examples(rust):
        if not (rust / f"output-{name}.txt").is_file():
            problems.append(f"rust/output-{name}.txt missing")
        if name[4:] not in numbers:
            problems.append(f"rust/examples/{name}.rs has no example folder {name[4:]}-*")
    return problems


def run_rust(rust: Path, name: str, timeout: int) -> tuple[int, str, float, int]:
    """`cargo run --release --example <name>` in rust/; stdout is the example's output (cargo writes to stderr)."""
    return run_measured(["cargo", "run", "--release", "--quiet", "--example", name], timeout, cwd=rust)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--only", action="append", default=[], help="run only examples whose folder name contains this")
    parser.add_argument("--timeout", type=int, default=900, help="seconds allowed per example (default 900)")
    parser.add_argument("--rtol", type=float, default=1e-9, help="relative tolerance for numbers (default 1e-9)")
    parser.add_argument("--structure-only", action="store_true", help="check files and scripts without running")
    parser.add_argument("--notebooks", action="store_true",
                        help="also re-execute each example's notebook.py and check its numbers (adds time)")
    parser.add_argument("--rust", action="store_true",
                        help="also run the Rust examples in rust/ and compare with rust/output-cardNN.txt (needs cargo)")
    args = parser.parse_args(argv)

    track = numbering(HERE / "examples", HERE / "summaries")
    print(f"{'PASS' if not track else 'FAIL'}  numbering: {CARDS} cards, examples/00-* to examples/{CARDS - 1:02d}-*, "
          "one summary each")
    for message in track:
        print(f"      {message}")
    examples = sorted(p for p in (HERE / "examples").iterdir() if p.is_dir())
    if args.only:
        examples = [p for p in examples if any(key in p.name for key in args.only)]
    if not examples:
        print("no example matched")
        return 1
    failed = 0
    for example in examples:  # one at a time, on purpose
        problems = structure(example, HERE / "summaries")
        note = ""
        measured = []
        if not problems and not args.structure_only:
            code, out, seconds, peak = run_example(example, args.timeout)
            note = f"run {figures(seconds, peak)}"
            if code == 124:
                problems.append(f"timed out after {args.timeout} s")
            elif code != 0:
                problems.append(f"run.sh exited with status {code}")
            else:
                problems += compare(out, (example / "output.txt").read_text(encoding="utf-8"), args.rtol)
        if not problems and args.notebooks:
            problems += notebook_problems(example, HERE / "summaries", args.timeout, execute=not args.structure_only,
                                          measure=measured)
            if measured:
                note += f"{'; ' if note else ''}notebook {figures(*measured[0])}"
        print(f"{'PASS' if not problems else 'FAIL'}  {example.name}" + (f" ({note})" if note else ""))
        for message in problems:
            print(f"      {message}")
        failed += bool(problems)
    print(f"\n{len(examples) - failed} of {len(examples)} examples passed")
    rust_failed = 0
    if args.rust:
        rust = HERE / "rust"
        layout = rust_structure(rust, HERE / "examples")
        for message in layout:
            print(f"FAIL  {message}")
        chosen = {card_number(p) for p in examples}
        names = [n for n in rust_examples(rust) if n[4:] in chosen]
        for name in names:  # one at a time as well
            stored = rust / f"output-{name}.txt"
            problems, note = [], ""
            if not stored.is_file():
                problems.append(f"{stored.name} missing")
            elif not args.structure_only:
                code, out, seconds, peak = run_rust(rust, name, args.timeout)
                note = f"run {figures(seconds, peak)}"
                if code == 124:
                    problems.append(f"timed out after {args.timeout} s")
                elif code != 0:
                    problems.append(f"cargo run exited with status {code}")
                else:
                    problems += compare(out, stored.read_text(encoding="utf-8"), args.rtol)
            print(f"{'PASS' if not problems else 'FAIL'}  rust {name}" + (f" ({note})" if note else ""))
            for message in problems:
                print(f"      {message}")
            rust_failed += bool(problems)
        print(f"\n{len(names) - rust_failed} of {len(names)} Rust examples passed")
        rust_failed += len(layout)
    return 1 if failed or rust_failed or track else 0


if __name__ == "__main__":
    sys.exit(main())
