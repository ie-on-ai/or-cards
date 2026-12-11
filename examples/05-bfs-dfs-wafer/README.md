# Card 5: Graph representation + BFS/DFS

A wafer bin map is a grid of dies, and moving to an orthogonal neighbour is one hop: the fewest hops between two
dies (breadth-first search, BFS) and a walk over a whole region (depth-first search, DFS) are the basic graph
traversals. The card builds a 4 x 4 map as a graph, runs both, and checks that the adjacency list and the adjacency
matrix agree.

## Model

Dies $V = \lbrace 0, \dots, 15 \rbrace$, die $(r, c)$ has index $4r + c$; edges join orthogonal neighbours:

$$
E = \bigl\lbrace \lbrace u, v \rbrace : \lvert r_u - r_v \rvert + \lvert c_u - c_v \rvert = 1 \bigr\rbrace, \qquad A_{uv} = \begin{cases} 1 & \lbrace u, v \rbrace \in E \\ 0 & \text{otherwise} \end{cases}
$$

The representation check is $N(u) = \lbrace v : A_{uv} = 1 \rbrace$ for every die, where $N(u)$ is the adjacency
list. BFS from die $s = 0$ computes the hop distance

$$
h(s) = 0, \qquad h(v) = 1 + \min_{u \in N(v)} h(u) \quad (v \ne s)
$$

level by level in $O(V + E)$; DFS visits every die reachable from $s$ once (preorder). The brute-force check is the
fewest edges over all simple paths from 0 to 15.

`model.py` uses NetworkX 3.7: `grid_2d_graph`, `single_source_shortest_path_length` (BFS), `dfs_preorder_nodes`,
`to_numpy_array` and `all_simple_paths`.

## Run

```
bash run.sh            # prints what output.txt holds
cd ../../rust && cargo run --release --example card05   # Rust counterpart (petgraph); stored output: rust/output-card05.txt
```

## Result

- BFS: die 0 -> die 15 = 6 hops (3 right + 3 down); brute force over all simple paths: 6 hops.
- DFS from die 0: 16 dies visited, all 16 reached.
- Adjacency list == adjacency matrix for every die: True (die 0 neighbours `[1, 4]`).

## Checked by

The brute force over all simple paths gives the same 6 hops, and the Rust counterpart (unit-weight Dijkstra and a
Dfs visitor in petgraph) gives 6 hops and 16 dies. The brute force scales only to tiny maps. See
[VERIFY.md](VERIFY.md).

## More

- Summary (English): [../../summaries/05.md](../../summaries/05.md)
