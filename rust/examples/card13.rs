// Card 13 - DSATUR graph coloring of a test-conflict graph (petgraph).
use petgraph::graph::UnGraph;
use petgraph::algo::dsatur_coloring;
fn main() {
    let g = UnGraph::<(),()>::from_edges(&[(0,1),(1,2),(2,0),(2,3),(3,4),(4,0)]);
    let (_col, ncolors) = dsatur_coloring(&g);
    println!("colors = {}", ncolors);
}
