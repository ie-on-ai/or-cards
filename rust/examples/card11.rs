// Card 11 - max-flow stocker->line (petgraph, Ford-Fulkerson).
use petgraph::graph::DiGraph;
use petgraph::algo::ford_fulkerson;
fn main() {
    let mut g = DiGraph::<(),u32>::new();
    for _ in 0..5 { g.add_node(()); }
    for (u,v,c) in [(0,1,10),(0,2,5),(1,2,3),(1,3,8),(2,3,7),(3,4,12)] { g.add_edge(u.into(), v.into(), c); }
    let (flow, _edges) = ford_fulkerson(&g, 0.into(), 4.into());
    println!("max flow = {}", flow);
}
