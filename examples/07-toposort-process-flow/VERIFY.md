# VERIFY - card 7, topological sort of a process flow
Versions: Python 3.12.12, NetworkX 3.7, rustworkx 0.18.1; Rust petgraph 0.8.3. Synthetic 7-step DAG.
deps: 0->1,1->2,2->3,2->4,3->5,4->5,5->6.
| Check | Result | Expected | Pass |
|---|---|---|---|
| (a) NetworkX toposort, every prereq before its step | True | valid order | pass |
| (b) rustworkx topological_sort valid | True ([0,1,2,4,3,5,6]) | valid order | pass |
| (c) hand Kahn's algorithm valid | True ([0,1,2,3,4,5,6]) | valid order | pass |
| (d) add 6->2: is DAG / find_cycle | False / cycle [(2,3),(3,5),(5,6),(6,2)] | cycle detected | pass |
| Rust card07 toposort + cycle | order [0,1,2,4,3,5,6]; is DAG false | same | pass |
Result: **PASS**. Topological order is not unique; the check is that every edge points forward, not a fixed order.
