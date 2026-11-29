// Card 10 - minimum spanning tree total cable length (petgraph).
use petgraph::graph::UnGraph;
use petgraph::algo::min_spanning_tree;
use petgraph::data::Element;
fn main() {
    let g = UnGraph::<(),i32>::from_edges(&[(0,1,4),(0,2,3),(1,2,1),(1,3,2),(2,3,4),(3,4,2),(4,5,3),(3,5,6),(2,4,5)]);
    let total: i32 = min_spanning_tree(&g).map(|e| match e { Element::Edge{weight,..} => weight, _ => 0 }).sum();
    println!("MST total = {} m", total);
}
