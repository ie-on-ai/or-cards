// Card 8 - Dijkstra fastest OHT route S->D (petgraph).
use petgraph::graph::UnGraph;
use petgraph::algo::dijkstra;
fn main() {
    let mut g = UnGraph::<&str,i32>::new_undirected();
    let s=g.add_node("S"); let a=g.add_node("A"); let b=g.add_node("B");
    let c=g.add_node("C"); let d=g.add_node("D"); let e=g.add_node("E");
    g.add_edge(s,a,7); g.add_edge(s,b,9); g.add_edge(s,e,14); g.add_edge(a,b,10);
    g.add_edge(a,c,15); g.add_edge(b,c,11); g.add_edge(b,e,2); g.add_edge(c,d,6); g.add_edge(e,d,9);
    let dist = dijkstra(&g, s, Some(d), |e| *e.weight());
    println!("S->D = {} s", dist[&d]);
}
