// Card 16 - shortest paths as DP (Bellman-Ford), negative credit + negative-cycle detection (petgraph).
use petgraph::graph::DiGraph;
use petgraph::algo::bellman_ford;
fn main() {
    let mut g = DiGraph::<(),f64>::new();
    for _ in 0..5 { g.add_node(()); }
    for (u,v,w) in [(0,1,1.0),(0,2,2.0),(2,1,-3.0),(1,3,4.0),(2,3,3.0),(3,4,2.0),(1,4,6.0)] { g.add_edge(u.into(), v.into(), w); }
    let paths = bellman_ford(&g, 0.into()).unwrap();
    println!("S->D = {}", paths.distances[4]);
    g.add_edge(1.into(), 2.into(), 1.0);
    println!("negative cycle detected: {}", bellman_ford(&g, 0.into()).is_err());
}
