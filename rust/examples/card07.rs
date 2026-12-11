// Card 7 - topological sort of a process-flow DAG; cycle detection (petgraph).
use petgraph::graph::DiGraph;
use petgraph::algo::toposort;
fn main() {
    let mut g = DiGraph::<(),()>::new();
    for _ in 0..7 { g.add_node(()); }
    for (u,v) in [(0,1),(1,2),(2,3),(2,4),(3,5),(4,5),(5,6)] { g.add_edge(u.into(), v.into(), ()); }
    let order = toposort(&g, None).unwrap();
    println!("order: {:?}", order.iter().map(|n| n.index()).collect::<Vec<_>>());
    g.add_edge(6.into(), 2.into(), ());
    println!("is DAG after adding cycle: {}", toposort(&g, None).is_ok());
}
