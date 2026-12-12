# OR cards: operations research for the shop floor

A track of 27 cards, one per shop-floor problem shape, grouped by algorithm family. Every card comes with a small
runnable example, the stored output of a verified run and a note on how that answer was checked independently.
The full list is in [`catalog.md`](catalog.md).

This release has cards 0 to 25. Card 26 (buffer sizing on a back-end line, a follow-up to card 19) is being rebuilt
and will follow.

| Family | Cards |
|---|---|
| Prologue: P vs NP, tractable vs hard | 0 |
| LP / MIP | 1-4 |
| Network / Graph | 5-13 (algorithms), 14-15 (models that build on them) |
| DP | 16-17 |
| Queueing / Simulation | 18-19 |
| Forecasting | 20 |
| Stochastic | 21 |
| Advanced follow-ups | 22-25 (each follows an earlier card; 26 to follow) |

## What is here

- `examples/<NN>-<name>/`: one example per card, `00` to `25`. Each folder has `model.py`, `run.sh`,
  `requirements.txt` (exact pins), `output.txt` (the output of a verified run) and `VERIFY.md` (the independent check
  that confirmed the answer). Cards 1-4, 14-15, 17-23 and 25 also have `notebook.py` and `notebook.ipynb`; cards 20 and
  24 also have `check.py` with its output `check_output.txt`. Cards 1, 2, 3, 8, 11, 12, 17, 18, 21 and 22 also include
  self-contained interactive marimo WASM demos (`demo.py`), runnable locally with `uvx marimo run --sandbox` or
  in-browser via `molab .../wasm`.
- `summaries/<NN>.md`: the summary of each card, with its sources. A card's text uses only figures that appear in its
  summary.
- `skills/which-or-problem/`: an Agent Skill for choosing, building and checking an OR model with these cards
  (`SKILL.md` and one reference file per algorithm type). The same skill is offered on the site's OR guide.
- `rust/`: Rust counterparts (petgraph) of cards 0, 5-13 and 16, with their stored outputs `output-cardNN.txt`.
- `kits/bumping-line/`: a synthetic wafer-level bumping and RDL line shared by cards 22 and 25, with its own check
  (`python3 kits/bumping-line/check_kit.py`, standard library only).
- `provenance/`: the record showing that the numbers of cards 1, 2 and 21 are not taken from the cited sources, and the
  script that repeats that check. The copies of the sources are not included; the record lists where they are.
- `ontology.json`, `cards/<NN>.json` and `lists/`: the track as data. Each card has one record: its family, class,
  tools, the ideas it teaches and the checks its `VERIFY.md` marks pass or fail. The lists name the families,
  classes, tools, ideas and kinds of check. The tables in `catalog.md` are written from these records.
  `bin/onto check` checks the records against the lists, and `bin/onto write --check` checks that the tables are
  current. `bin/onto index` builds a searchable index for `bin/onto sql "..."`. `bin/onto` builds the checker from
  github.com/ie-on-ai/engineer-ontology, at the commit `tools/onto.pin` names. It needs Rust's cargo.
- `check_examples.py` and `tests/`: the re-run checker and its tests.

## Data

Synthetic or textbook-style numbers only, invented for these cards. Two follow-ups also read public benchmark files
that they download at run time and do not include. Card 23 fetches the Haverly pooling instance from MINLPLib (to
check its own transcription of the model) without a checksum. Card 24 fetches the PySCFabSim simulator (at a pinned
commit) and the public SMT2020 fab model (about 110 MB) and checks each against a pinned SHA-256 before use. Downloads
go to the example's `.cache/`, which is not committed. No company data.

## Run one example

Needs [uv](https://docs.astral.sh/uv/). Each `run.sh` builds a throwaway Python 3.12 environment from the folder's
pinned `requirements.txt` and runs `model.py`:

```
bash examples/01-product-mix/run.sh
```

A Rust counterpart (needs cargo): `cd rust && cargo run --release --example card08`.

## Re-run and compare everything

```
python3 check_examples.py                 # all 26 examples, compared with their output.txt
python3 check_examples.py --only 04       # one example (any part of the folder name)
python3 check_examples.py --structure-only
python3 check_examples.py --notebooks     # also re-execute each notebook.py
python3 check_examples.py --rust          # also run the Rust examples (needs cargo)
python3 -m unittest discover -s tests     # tests of the checker
```

The checker first checks the numbering (folders `00` to `25` without gaps, one summary each), then runs each example
and compares every number it prints with the stored `output.txt` (relative tolerance 1e-9; timings ignored). Exit
status 1 means an example failed, for example after a package update changed an answer. Examples run strictly one at a
time, never in parallel: a run can use hundreds of MB. The report shows each run's wall time and peak memory; these
figures are never part of an example's own output.

## discopt as the modelling layer: risk and fallback

The algebraic cards write their model in [discopt](https://pypi.org/project/discopt/) (EPL-2.0), which turns the
expressions into a model object that is solved by discopt's own call and exported as `.mps` for other solvers. The
package is young: version 0.12.0, a single main author, frequent releases, and `pounce-solver` (also 0.x) comes with it.
What limits the risk:

- **Exact pins.** Every card that uses it pins `discopt==0.12.0` and `pounce-solver==0.16.0` in `requirements.txt`; no
  other pin changes with it. A newer release is adopted card by card, not by accident.
- **Drift is caught.** `check_examples.py` re-runs each example and notebook from the pinned requirements and compares
  every printed number with the stored copy (rtol 1e-9), so a release that changes an answer fails the check.
- **Fallback.** The model can be exported as `.mps` (and `.lp`); the notebooks' `## 검증` section already solves that file
  with another solver. If discopt stopped working, the exported file and the math in the notebook's LaTeX block remain.
- **Solvers stay independent.** discopt is only the modelling layer. HiGHS, SCIP, SciPy, PuLP, OR-Tools and CP-SAT are
  separate packages and every card checks its result with at least one of them besides discopt's own solve. discopt
  gives no ranging, so card 22 reads the ranges from the exported file in HiGHS.
- Cards whose model is not algebraic (job shop, routing, simulation, forecasting, queues) keep their code and get the
  formulation as LaTeX only.

## Licence

Copyright 2026 Kay Park.

- **Code** (`*.py`, `*.rs`, `*.sh`, the code cells of the notebooks, the checker and its tests): Apache License 2.0
  (`LICENSE`), a permissive open-source licence: anyone may use, change and share it, also commercially, as long as the
  licence text and notices go with it.
- **Text** (the summaries, `VERIFY.md` notes, READMEs, the catalog, the provenance record, the skill in `skills/`
  and the prose of the notebooks): Creative Commons Attribution 4.0 International (CC BY 4.0), see
  [`CONTENT-LICENSE.md`](CONTENT-LICENSE.md).
- **Other people's work** keeps its own terms: third-party packages (the pinned `requirements.txt` of each example,
  petgraph in `rust/`), and the teaching sources, papers, patents, datasets and simulator that the cards link to or
  download. See [`SOURCES.md`](SOURCES.md).

Contributions: see [`CONTRIBUTING.md`](CONTRIBUTING.md).
