---
name: which-or-problem
description: 'Use when a production problem (what to make, which job on which machine, which route, how much stock) has to be matched to an OR model before it is solved: writing the decision, constraints and objective in plant terms, naming the algorithm type (LP/MIP, graph, DP, queueing and simulation, forecasting, stochastic), saying so when no card fits, starting from a card''s public example, checking the answer a second way, and reporting it with its evidence labels and limits.'
---

# Which OR problem is your production problem?

## Overview
A shop-floor decision problem becomes a provable, reproducible answer in six steps: state it, classify it, pick the card, start from the card's public example, check the answer the way the card does, and report it with its evidence and limits. Each card is a runnable example with a README (model and result), a VERIFY.md (the independent check) and a `model.py`. All numbers in the cards are synthetic or textbook-style; they are not plant data. Do not give a number or claim that the card, its example folder or its summary does not state.

## The procedure
1. **State the problem in the shop's words.** Write down the decision (what is chosen), the constraints (what limits it: hours, specs, due dates, loads) and the objective (what is maximised or minimised). Use the shop's units. If the objective or a constraint is missing, ask. Do not guess a value; mark it as a placeholder.
2. **Classify the problem.** Name its shape (what is decided), its algorithm type (LP/MIP, graph, DP, queueing/simulation, forecasting, stochastic) and which side of the P/NP line it sits on, using card 0 ([card page](https://ie-on-ai.github.io/en/guides/which-or-problem/card-00/), [example](https://github.com/ie-on-ai/or-cards/tree/main/examples/00-p-vs-np)):
   - Sending a carrier to one tool is a shortest-path problem, in P. A fast exact algorithm (Dijkstra) solves it; card 0 times it from 50 to 400 nodes in milliseconds. Use the exact algorithm.
   - Visiting every tool once and returning (the travelling salesman problem) is NP-hard. Brute force over all tours grows as (n-1)!, and no fast exact algorithm is known. Use a solver or a heuristic and check it against an exact method on a small instance (card 15 does this for routing).
   - Exact graph colouring is also NP-hard (card 13); a greedy colouring is fast but not always minimal.
   - Wall times depend on the machine. The claim is the growth class. P vs NP is open.
3. **Pick the card.** Match the shape to one row. Open the card page for the question it answers and the example folder for the files. If no row fits, say so and do not force a fit. Card 26 (buffer sizing on a back-end line, after card 19) is being rebuilt and has no page or example yet; name it as being rebuilt, with no link.

| Problem shape | Card | Example folder | Card page |
|---|---|---|---|
| Fast exact vs hard: route to one tool vs visit all | 0. P vs NP: tractable vs hard | [00-p-vs-np](https://github.com/ie-on-ai/or-cards/tree/main/examples/00-p-vs-np) | [card 0](https://ie-on-ai.github.io/en/guides/which-or-problem/card-00/) |
| Which products to make under shared capacity; value of an extra hour | 1. Product mix under capacity | [01-product-mix](https://github.com/ie-on-ai/or-cards/tree/main/examples/01-product-mix) | [card 1](https://ie-on-ai.github.io/en/guides/which-or-problem/card-01/) |
| Cheapest recipe meeting content and impurity specs | 2. Blending / recipe ratios | [02-blending](https://github.com/ie-on-ai/or-cards/tree/main/examples/02-blending) | [card 2](https://ie-on-ai.github.io/en/guides/which-or-problem/card-02/) |
| Big lots vs small lots: setups against inventory | 3. Lot sizing with setups | [03-lot-sizing](https://github.com/ie-on-ai/or-cards/tree/main/examples/03-lot-sizing) | [card 3](https://ie-on-ai.github.io/en/guides/which-or-problem/card-03/) |
| Orders on machines with due dates and a maintenance window | 4. Job-shop / flow-shop scheduling | [04-job-shop](https://github.com/ie-on-ai/or-cards/tree/main/examples/04-job-shop) | [card 4](https://ie-on-ai.github.io/en/guides/which-or-problem/card-04/) |
| Fewest hops on a wafer map; walk a region | 5. Graph representation + BFS/DFS | [05-bfs-dfs-wafer](https://github.com/ie-on-ai/or-cards/tree/main/examples/05-bfs-dfs-wafer) | [card 5](https://ie-on-ai.github.io/en/guides/which-or-problem/card-05/) |
| Defect clusters: scratch vs random particles | 6. Connected components / union-find | [06-components-defect-cluster](https://github.com/ie-on-ai/or-cards/tree/main/examples/06-components-defect-cluster) | [card 6](https://ie-on-ai.github.io/en/guides/which-or-problem/card-06/) |
| Process-step order; circular dependency | 7. Topological sort (DAG) | [07-toposort-process-flow](https://github.com/ie-on-ai/or-cards/tree/main/examples/07-toposort-process-flow) | [card 7](https://ie-on-ai.github.io/en/guides/which-or-problem/card-07/) |
| Fastest carrier route between tools | 8. Dijkstra shortest path | [08-dijkstra-oht](https://github.com/ie-on-ai/or-cards/tree/main/examples/08-dijkstra-oht) | [card 8](https://ie-on-ai.github.io/en/guides/which-or-problem/card-08/) |
| Re-entrant flow loops | 9. Strongly connected components | [09-scc-reentrant](https://github.com/ie-on-ai/or-cards/tree/main/examples/09-scc-reentrant) | [card 9](https://ie-on-ai.github.io/en/guides/which-or-problem/card-09/) |
| Least cable to link all tools | 10. Minimum spanning tree | [10-mst-facility](https://github.com/ie-on-ai/or-cards/tree/main/examples/10-mst-facility) | [card 10](https://ie-on-ai.github.io/en/guides/which-or-problem/card-10/) |
| Throughput ceiling and bottleneck link | 11. Max-flow / min-cut | [11-maxflow-line-capacity](https://github.com/ie-on-ai/or-cards/tree/main/examples/11-maxflow-line-capacity) | [card 11](https://ie-on-ai.github.io/en/guides/which-or-problem/card-11/) |
| Most jobs placed on allowed machines | 12. Bipartite matching | [12-matching-assignment](https://github.com/ie-on-ai/or-cards/tree/main/examples/12-matching-assignment) | [card 12](https://ie-on-ai.github.io/en/guides/which-or-problem/card-12/) |
| Conflicting tests into the fewest time slots | 13. Graph coloring | [13-coloring-test-schedule](https://github.com/ie-on-ai/or-cards/tree/main/examples/13-coloring-test-schedule) | [card 13](https://ie-on-ai.github.io/en/guides/which-or-problem/card-13/) |
| Assignment, transport and routes as min-cost flow | 14. Network-flow and assignment modelling | [14-network-flow-model](https://github.com/ie-on-ai/or-cards/tree/main/examples/14-network-flow-model) | [card 14](https://ie-on-ai.github.io/en/guides/which-or-problem/card-14/) |
| Delivery rounds with a carrier load limit | 15. Material-handling routing (VRP) | [15-material-routing](https://github.com/ie-on-ai/or-cards/tree/main/examples/15-material-routing) | [card 15](https://ie-on-ai.github.io/en/guides/which-or-problem/card-15/) |
| Least-cost route with a credit (negative cost) | 16. Shortest paths as DP (Bellman-Ford) | [16-dp-shortest-paths](https://github.com/ie-on-ai/or-cards/tree/main/examples/16-dp-shortest-paths) | [card 16](https://ie-on-ai.github.io/en/guides/which-or-problem/card-16/) |
| How much to make or order under uncertain demand | 17. Inventory and safety stock | [17-inventory](https://github.com/ie-on-ai/or-cards/tree/main/examples/17-inventory) | [card 17](https://ie-on-ai.github.io/en/guides/which-or-problem/card-17/) |
| WIP and cycle time at a tool; dispatching order | 18. WIP, cycle time and dispatching | [18-wip-dispatching](https://github.com/ie-on-ai/or-cards/tree/main/examples/18-wip-dispatching) | [card 18](https://ie-on-ai.github.io/en/guides/which-or-problem/card-18/) |
| Smallest buffer that meets a throughput target | 19. Simulation + optimization | [19-sim-opt-buffer](https://github.com/ie-on-ai/or-cards/tree/main/examples/19-sim-opt-buffer) | [card 19](https://ie-on-ai.github.io/en/guides/which-or-problem/card-19/) |
| Volume forecast; beat the naive baseline | 20. Demand / volume forecasting | [20-forecasting](https://github.com/ie-on-ai/or-cards/tree/main/examples/20-forecasting) | [card 20](https://ie-on-ai.github.io/en/guides/which-or-problem/card-20/) |
| Tool renewal / PM timing under failure risk | 21. Maintenance and renewal | [21-maintenance-renewal](https://github.com/ie-on-ai/or-cards/tree/main/examples/21-maintenance-renewal) | [card 21](https://ie-on-ai.github.io/en/guides/which-or-problem/card-21/) |
| How far a shadow price holds (follows 1) | 22. Shadow-price validity ranges (HiGHS ranging) | [22-shadow-price-ranges](https://github.com/ie-on-ai/or-cards/tree/main/examples/22-shadow-price-ranges) | [card 22](https://ie-on-ai.github.io/en/guides/which-or-problem/card-22/) |
| Shared tank with a mix-dependent level, non-convex (follows 2) | 23. Pooling (Haverly, SCIP) | [23-pooling](https://github.com/ie-on-ai/or-cards/tree/main/examples/23-pooling) | [card 23](https://ie-on-ai.github.io/en/guides/which-or-problem/card-23/) |
| Dispatching rules in a large re-entrant fab (follows 18) | 24. Wafer-fab dispatching at scale (SMT2020, PySCFabSim) | [24-fab-dispatching](https://github.com/ie-on-ai/or-cards/tree/main/examples/24-fab-dispatching) | [card 24](https://ie-on-ai.github.io/en/guides/which-or-problem/card-24/) |
| PM timing with a q-time zone, as an MDP (follows 21) | 25. Plating-tool PM timing with the descum q-time | [25-plating-maintenance-qtime](https://github.com/ie-on-ai/or-cards/tree/main/examples/25-plating-maintenance-qtime) | [card 25](https://ie-on-ai.github.io/en/guides/which-or-problem/card-25/) |

4. **Start from the card's example.** Clone or download its folder and run `bash run.sh`. It builds a throwaway environment from the folder's `requirements.txt` (needs `uv`) and prints what `output.txt` holds. Compare the output with the README's Result. Then adapt `model.py` to your data and keep the pinned requirements: the versions are part of what was checked. Some examples download public files at run time (cards 23 and 24); their READMEs say so.
5. **Check the answer the way the card's VERIFY.md does.** A solver's "optimal" status is not a check. Use the pattern for the card's type, and load the reference file for the details, the equations and the card's own numbers:
   - LP/MIP: re-solve with a changed right-hand side, solve the dual, run a second solver on the exported model, solve a tiny case by hand or brute force, and give each shadow price with its valid range. See `references/lp-mip.md`.
   - Graph: a second library, a hand implementation, and a brute force on the small instance. See `references/graph.md`.
   - DP: a hand-filled table or a closed form, a brute force on the grid, a simulation of the policy. See `references/dp.md`.
   - Queueing and simulation: several seeds, 95 % confidence intervals, and a closed form, Little's law or an exact solution. A rule that differs from another counts only when the paired difference is larger than its interval. See `references/queueing-simulation.md`.
   - Forecasting: beat the naive baseline (same month last year), with the error measure and verdict rule fixed before the run. See `references/forecasting.md`.
   - MDP and renewal: closed form or hand check plus simulation with intervals; for an MDP, value-iteration bounds, policy iteration and an LP. See `references/stochastic.md`.

   Agreement with a second method is evidence, not a guarantee. A simulation that reuses the model's own assumptions checks the arithmetic, not the assumptions.
6. **Report the answer with evidence and limits.** Give the answer in the shop's words, then:
   - the check you ran and its result, with the numbers;
   - the evidence label of each source claim, used as the cards use them:
     - **reported**: a paper's or vendor's results about its own method (the authors' own results);
     - **independent**: only where a source evaluates someone else's method or tool;
     - **official**: an organisation's own announcement;
     - **reproduction**: only a re-run of someone's result. Running the card's own example or check is a reproduction of the card's result;
   - the card's limits, from its reference entry, and what you did not test;
   - the assumptions you made where the shop gave no value.

   Say plainly when the answer is a simulation estimate, a heuristic result or a local optimum. A result with no check beside it is a proof of concept, not an answer.

## When to stop and ask
- The shop has not said what is decided, what limits it or what is optimised. Step 1 comes first.
- No card's shape fits. Say which parts match which card and which do not; do not stretch a card to cover them.
- A value in the model is a guess (a rate, a cost, a probability). The cards say the same of their own numbers: assumed, not from a plant. Ask for the real value or report the result as conditional on the guess.
- The problem is NP-hard at the shop's size and no exact check is possible. Report the result as a heuristic's, with the check you could run on a smaller instance.

## Rules
- Do not claim more than the card, its README, VERIFY.md and summary state. Copy equations and numbers exactly; keep the hedges ("evidence, not a guarantee", "not tested", "estimate").
- The cards use synthetic numbers. Do not present them as plant data or name a company as their user.
- Links in your answer go to the public addresses in this file and the reference files only.
