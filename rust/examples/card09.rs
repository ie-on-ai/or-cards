// Card 9 - strongly connected components of a re-entrant flow (petgraph, Kosaraju).
use petgraph::graph::DiGraph;
use petgraph::algo::kosaraju_scc;
fn main() {
    let mut g = DiGraph::<(),()>::new();
    for _ in 0..7 { g.add_node(()); }
    for (u,v) in [(0,1),(1,2),(2,1),(2,3),(3,4),(4,5),(5,3),(5,6)] { g.add_edge(u.into(), v.into(), ()); }
    let mut scc = kosaraju_scc(&g);
    for c in &mut scc { c.sort_by_key(|n| n.index()); }
    scc.sort_by_key(|c| c[0].index());
    let out: Vec<Vec<usize>> = scc.iter().map(|c| c.iter().map(|n| n.index()).collect()).collect();
    println!("{:?}", out);
}
