# Card 4: Job-shop / flow-shop scheduling

Orders, machines and due dates collide: each job visits the machines in its own order, work piles up in front of one
machine while another idles, and a maintenance stop can push the finish of everything back. The card finds the
schedule with the earliest finish of all work (makespan) for the classic ft06 instance (6 jobs x 6 machines) and for
a 4 x 3 toy with and without a maintenance window.

## Model

Job $j$ has operations $k = 1, \dots, n_j$ in a fixed order; operation $(j, k)$ needs machine $\mu_{jk}$ for
$d_{jk}$ hours. Decision variables: start times $s_{jk}$ and the makespan $C_{\max}$.

$$
\begin{aligned}
\min\quad & C_{\max} && \text{(makespan)} \\
\text{s.t.}\quad & C_{\max} = \max_{j} \left( s_{j, n_j} + d_{j, n_j} \right) && \text{(makespan)} \\
& s_{j,k} \ge s_{j,k-1} + d_{j,k-1} && \forall j,\ k = 2, \dots, n_j \quad \text{(precedence)} \\
& s_{jk} + d_{jk} \le s_{j'k'} \ \lor \ s_{j'k'} + d_{j'k'} \le s_{jk} && \forall (j,k) \ne (j',k') \text{ with } \mu_{jk} = \mu_{j'k'} \quad \text{(no overlap)} \\
& s_{jk} + d_{jk} \le a \ \lor \ s_{jk} \ge a + \ell && \forall (j,k) \text{ with } \mu_{jk} = m_0 \quad \text{(maintenance)} \\
& s_{jk} \in \lbrace 0, \dots, T \rbrace, \quad C_{\max} \in \lbrace 0, \dots, T \rbrace && \forall j, k \quad \text{(domains)}
\end{aligned}
$$

Maintenance (toy only): machine $m_0 = 1$ is down from $a = 4$ for $\ell = 3$ hours, i.e. during $[4, 7)$. The
horizon $T$ is the sum of all operation times, plus $\ell$ when there is a window. All times are integers.

`model.py` solves this with OR-Tools CP-SAT 9.15.6755: each operation is an interval variable, every machine gets
`add_no_overlap` (the maintenance block is a fixed interval on machine 1), and `add_max_equality` sets $C_{\max}$;
8 workers, limits 60 s and 4000 MB.

## Run

```
bash run.sh            # prints what output.txt holds
```

## Result

- ft06: `OPTIMAL makespan=55 bound=55.0`, equal to the published optimum 55.
- Toy without maintenance: makespan 12; brute force 12.
- Toy with machine 1 down during [4, 7): makespan 15; brute force 15. The maintenance stop costs 15 - 12 = 3 hours.

## Checked by

ft06 matches 55, the lower bound and best known value in Weise's jsspInstancesAndResults table; an independent check
of each schedule (job order, no machine overlap, the window) recomputes 55, 12 and 15; for the toy, a brute force
over all (4!)^3 = 13 824 machine-order combinations (1 860 of them deadlock-free) gives 12 and 15. See
[VERIFY.md](VERIFY.md).

## More

- Summary (Korean): [../../summaries/04.md](../../summaries/04.md)
- Notebook: [notebook.ipynb](notebook.ipynb)
