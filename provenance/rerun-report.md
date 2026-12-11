# Re-run of the OR cards, 2026-12-11

Everything below was run or re-opened on 2026-12-11. The stored outputs, notebooks and source checks stand as the
output of this re-run. The changes are in the commit that adds this file. The main session re-ran every check below on its own before
committing, with the same results.

## Re-run results

| Check | Result |
|---|---|
| `python3 check_examples.py --rust` (`provenance/rerun-check.txt`) | 26 of 26 examples and 11 of 11 Rust examples pass, exit 0; run twice (start and end), identical result |
| `examples/20-forecasting/check.py` against `check_output.txt` | pass |
| `examples/24-fab-dispatching/check.py` against `check_output.txt` | pass (only these two cards have a `check.py`) |
| `python3 kits/bumping-line/check_kit.py` | PASS |
| `python3 -m unittest discover -s tests` | 32 tests, OK |
| 14 notebooks (`notebook.py` executed from the pinned requirements, one at a time) | every printed number matches the stored notebook (rtol 1e-9, timings dropped); `notebook.ipynb` files replaced by the fresh executions |

"Pass" means the numbers printed match the stored output at rtol 1e-9; timings and layout are ignored.
No example output changed, so no `output.txt` was edited.
Not re-run: nothing in the repo; `provenance/check-cards-1-2-10.sh` needs local source copies that are not committed.

## Source checks re-opened 2026-12-11

Still say what the text says (dates in the cards changed to 2026-12-11): discopt licence EPL-2.0 (PyPI and GitHub),
OR-Tools Apache-2.0 (PyPI), OR-Tools routing documentation ("not optimal" wording), MINLPLib licence CC-BY 4.0 and the
`haverly` bounds, MIT OCW 15.053 licence and its three quotes, the TU/e PDF (licence and quotes), the three Google Patents
pages (quotes and publication dates), the two imapsource papers (both PDFs opened; rules, table values and quotes found).
The Mittelmann statements of cards 4 and 15 hold (no CP-SAT item; OR-Tools only as GLOP and PDLP; TSP and CVRP entries exist).

Changed in wording because the source changed:
- Card 25 (`summaries/25.md`, `notebook.py`): the versions are the pinned ones; PyPI's newest today are numpy 2.5.5,
  scipy 1.18.1, highspy 1.16.1 (the text no longer calls the pins "latest").
- Cards 1, 2 (`summaries/`, card 2 notebook): LPopt page date now 2026-11-19. Counts re-verified (65 problems, 16 undisclosed).
- Card 3 (`summaries/03.md`, notebook): MILP page date now 2026-11-20; 240 problems, 12 cores, 2 h re-verified. "default
  settings" and "public" are not on the page and were dropped; the page says the instances are preprocessed.
- Card 22 (`summaries/22.md`, `notebook.py`, `notebook.ipynb`; fixed in the main session's review of this re-run):
  the re-dated sentence called the pinned numpy 2.5.4 and highspy 1.16.0 the newest on PyPI on 2026-12-11, but PyPI's
  newest that day were numpy 2.5.5 (released 2026-11-15 21:30 UTC) and highspy 1.16.1 (2026-12-02). Reworded as card 25:
  the pins, their release dates, and the newest versions on 2026-12-11.
- Card 23 (`summaries/23.md`, notebook): MINLPLib "Last updated" now reads 2026-12-11.
- Card 20 (`summaries/20.md`, notebook): fpp3 page now shows "Modified 05 December 2026".
- `kits/bumping-line/README.md`: the negative search (public OR models or benchmarks for bumping, RDL and FOWLP lines) was
  repeated on arXiv and Crossref; none found.
- `SOURCES.md`: MINLPLib licence re-found.

## Dates

- Source-check dates changed to 2026-12-11: in summaries 1 to 4, 14, 15, 22, 23, 25, the matching `notebook.py`, the
  `VERIFY.md` files of cards 15, 22, 23, 25, `examples/22-shadow-price-ranges/model.py`, `kits/bumping-line/README.md`, `SOURCES.md`.
- Run timestamps in the 14 notebooks: replaced by this re-run's executions.
- Third-party dates left as they are (release dates, page dates, publication dates, news items).
- Scan of every tracked file for dates before 2026-11-18 (ISO, month names, Korean forms): what remains is third-party
  (package releases, pinned versions, news and blog dates, a commit date of an upstream repository, archive snapshots).
  The 2026-11-28 provenance record `provenance/2026-11-28-cards-1-2-10.md` is dated after the cutoff and was not changed.

## Open

None for these cards.
