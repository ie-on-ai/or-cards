// Card 12 - maximum bipartite matching, jobs->machines (petgraph).
use petgraph::graph::UnGraph;
use petgraph::algo::maximum_matching;
fn main() {
    let g = UnGraph::<(),()>::from_edges(&[(0,4),(0,5),(1,4),(2,5),(2,6),(3,6),(3,7)]);
    let m = maximum_matching(&g);
    println!("matching size = {}", m.len());
}
