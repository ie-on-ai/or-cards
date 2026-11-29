// Card 0 (prologue) - P vs NP: Dijkstra (P) is fast; brute-force TSP (NP-hard) blows up (petgraph).
use petgraph::graph::UnGraph;
use petgraph::algo::dijkstra;
fn next_perm(p: &mut [usize]) -> bool {
    let n = p.len();
    let mut i = n - 1;
    while i > 0 && p[i-1] >= p[i] { i -= 1; }
    if i == 0 { return false; }
    let mut j = n - 1;
    while p[j] <= p[i-1] { j -= 1; }
    p.swap(i-1, j);
    p[i..].reverse();
    true
}
fn main() {
    // P side: Dijkstra S->D = 20 (same bay graph as card 8).
    let mut g = UnGraph::<&str,i32>::new_undirected();
    let s=g.add_node("S"); let a=g.add_node("A"); let b=g.add_node("B");
    let c=g.add_node("C"); let d=g.add_node("D"); let e=g.add_node("E");
    g.add_edge(s,a,7); g.add_edge(s,b,9); g.add_edge(s,e,14); g.add_edge(a,b,10);
    g.add_edge(a,c,15); g.add_edge(b,c,11); g.add_edge(b,e,2); g.add_edge(c,d,6); g.add_edge(e,d,9);
    let dist = dijkstra(&g, s, Some(d), |e| *e.weight());
    println!("P: Dijkstra S->D = {}", dist[&d]);
    // NP-hard side: brute-force TSP on a fixed 6-city matrix, (6-1)! = 120 tours.
    let d6 = [[0,2,9,10,7,5],[2,0,6,4,3,8],[9,6,0,8,5,6],[10,4,8,0,6,9],[7,3,5,6,0,4],[5,8,6,9,4,0]];
    let mut perm = [1usize,2,3,4,5];
    let mut best = i32::MAX; let mut tours = 0;
    loop {
        let route = [0, perm[0], perm[1], perm[2], perm[3], perm[4], 0];
        let cost: i32 = (0..6).map(|i| d6[route[i]][route[i+1]]).sum();
        if cost < best { best = cost; }
        tours += 1;
        if !next_perm(&mut perm) { break; }
    }
    println!("NP-hard: TSP n=6 tours={} optimum={}", tours, best);
}
