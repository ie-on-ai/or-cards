// Card 5 - BFS/DFS on a 4x4 wafer grid (petgraph). Fewest hops via unit-weight Dijkstra; DFS visit count.
use petgraph::graph::{UnGraph, NodeIndex};
use petgraph::algo::dijkstra;
use petgraph::visit::Dfs;
fn main() {
    let mut edges = vec![];
    for r in 0..4 { for c in 0..4 {
        let u = r*4+c;
        if c+1<4 { edges.push((u, u+1)); }
        if r+1<4 { edges.push((u, u+4)); }
    }}
    let g = UnGraph::<(),()>::from_edges(&edges);
    let dist = dijkstra(&g, NodeIndex::new(0), Some(NodeIndex::new(15)), |_| 1);
    println!("die 15 = {} hops", dist[&NodeIndex::new(15)]);
    let mut dfs = Dfs::new(&g, 0.into()); let mut n = 0;
    while dfs.next(&g).is_some() { n += 1; }
    println!("DFS visited {} dies", n);
}
