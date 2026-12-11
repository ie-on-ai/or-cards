// Card 6 - connected components: a scratch chain of 6 failing dies + 3 isolated fails (petgraph).
use petgraph::graph::UnGraph;
use petgraph::algo::connected_components;
fn main() {
    let mut g = UnGraph::<(),()>::new_undirected();
    for _ in 0..9 { g.add_node(()); }
    for (u,v) in [(0,1),(1,2),(2,3),(3,4),(4,5)] { g.add_edge(u.into(), v.into(), ()); }
    println!("clusters = {}", connected_components(&g));
}
