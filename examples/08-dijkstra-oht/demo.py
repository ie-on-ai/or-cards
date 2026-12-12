# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "scipy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 8 interactive WASM demo: step-by-step Dijkstra OHT bay routing with live edge-weight scrubbing."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import heapq
    import math

    import marimo as mo
    from wigglystuff import ObservablePlot, PlaySlider, TangleLatex

    NODES = ("S", "A", "B", "E", "C", "D")
    POS = {
        "S": (0.0, 1.5),
        "A": (1.6, 2.7),
        "B": (1.6, 1.4),
        "E": (1.6, 0.2),
        "C": (3.4, 2.5),
        "D": (3.8, 1.0),
    }
    DEFAULT_EDGES = {
        ("S", "A"): 7.0,
        ("S", "B"): 9.0,
        ("S", "E"): 14.0,
        ("A", "B"): 10.0,
        ("A", "C"): 15.0,
        ("B", "C"): 11.0,
        ("B", "E"): 2.0,
        ("C", "D"): 6.0,
        ("E", "D"): 9.0,
    }

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def _adj(weights: dict[tuple[str, str], float]) -> dict[str, list[tuple[str, float]]]:
        adj: dict[str, list[tuple[str, float]]] = {u: [] for u in NODES}
        for (u, v), w in weights.items():
            adj[u].append((v, float(w)))
            adj[v].append((u, float(w)))
        for u in adj:
            adj[u].sort()
        return adj

    def dijkstra_trace(weights: dict[tuple[str, str], float], source: str = "S", target: str = "D"):
        """Run Dijkstra and capture each node-settling snapshot for PlaySlider stepping."""
        adj = _adj(weights)
        dist = {n: math.inf for n in NODES}
        prev: dict[str, str | None] = {n: None for n in NODES}
        dist[source] = 0.0
        settled: set[str] = set()
        heap: list[tuple[float, str]] = [(0.0, source)]

        steps = [{
            "step": 0,
            "current": None,
            "dist": dict(dist),
            "prev": dict(prev),
            "settled": set(),
            "frontier": {source},
            "relaxed": [],
        }]

        while heap:
            d_u, u = heapq.heappop(heap)
            if u in settled:
                continue
            settled.add(u)
            relaxed = []
            for v, w in adj[u]:
                if v in settled:
                    continue
                old_d = dist[v]
                cand = d_u + w
                improved = cand < old_d - 1e-12
                if improved:
                    dist[v] = cand
                    prev[v] = u
                    heapq.heappush(heap, (cand, v))
                relaxed.append((u, v, old_d, cand, improved))
            frontier = {n for n in NODES if n not in settled and math.isfinite(dist[n])}
            steps.append({
                "step": len(steps),
                "current": u,
                "dist": dict(dist),
                "prev": dict(prev),
                "settled": set(settled),
                "frontier": frontier,
                "relaxed": relaxed,
            })

        path: list[str] = []
        cur: str | None = target
        while cur is not None:
            path.append(cur)
            cur = prev[cur]
        path.reverse()
        return steps, path, float(dist[target])

    def _brute_force_shortest(weights: dict[tuple[str, str], float], source: str = "S", target: str = "D") -> float:
        adj = _adj(weights)
        best = math.inf

        def dfs(u: str, total: float, seen: set[str]) -> None:
            nonlocal best
            if u == target:
                best = min(best, total)
                return
            for v, w in adj[u]:
                if v not in seen:
                    dfs(v, total + w, seen | {v})

        dfs(source, 0.0, {source})
        return best

    def verify_baseline() -> None:
        """Guard that default edge weights reproduce Card 8 output.txt."""
        steps, path, total = dijkstra_trace(DEFAULT_EDGES)
        assert path == ["S", "B", "E", "D"], f"unexpected path {path}"
        assert abs(total - 20.0) < 1e-9
        assert abs(_brute_force_shortest(DEFAULT_EDGES) - 20.0) < 1e-9
        assert len(steps) == 7

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 8. Dijkstra 최단 경로: OHT 반송 경로와 단계별 확정",
            "intro": (
                "수식의 구간 주행 시간($w_{uv} \\ge 0$)을 **드래그해 바꾸거나**, 아래 재생 슬라이더로 노드가 하나씩 **확정(settled)**되는 과정을 따라가 보세요. "
                "예: `w_BE`를 `2 → 8`로 늘리면 경로가 `S→B→E→D`에서 `S→E→D`로 바뀝니다. *(가상 수치)*"
            ),
            "eq_hint": "구간 시간 `9, 2, 9, 14, 11`을 드래그해 보세요 (모두 0 이상이어야 Dijkstra가 성립합니다).",
            "notes": {
                "relax": "아직 확정 안 된 노드 중 거리 $d(u)$가 가장 작은 노드를 꺼내 인접 간선을 완화합니다",
                "alt": "대체 직행 구간 $S\\!\\to\\!E$ (`14s`) — `w_SB + w_BE`가 `14`를 넘으면 이쪽으로 우회합니다",
            },
            "play_lbl": "Dijkstra 탐색 단계",
            "route_hdr": "### 최단 경로 (`S → D`): `{route}` · 총 **{total:.0f} s**{delta}",
            "delta": "직전 대비",
            "step_init": "초기화: 출발점 `S`의 거리 `0`, 나머지 `∞`",
            "step_pop": "단계 `{k}/{tot}`: **`{u}`** 확정 (`d={d:.0f} s`) — {relax_txt}",
            "no_relax": "갱신된 이웃 없음",
            "tbl_hdr": "| 노드 | 거리 d(v) | 직전 노드 | 상태 |",
            "st_cur": "방금 확정",
            "st_set": "확정 (Settled)",
            "st_fro": "후보 (Frontier)",
            "st_un": "미방문",
            "graph_title": "OHT 베이 그래프 (`S`: Stocker → `D`: 목적 설비)",
            "footer": "출처: `or-cards` [examples/08-dijkstra-oht](https://github.com/ie-on-ai/or-cards/tree/main/examples/08-dijkstra-oht) (`model.py`, `VERIFY.md`) · 합성 데이터 · 브라우저(WASM) 실행.",
        },
        "en": {
            "title": "# Card 8. Dijkstra Shortest Path: OHT Route & Step-by-Step Settling",
            "intro": (
                "**Drag segment travel times** ($w_{uv} \\ge 0$) inside the equation or use the play slider to step through how Dijkstra settles nodes. "
                "Try dragging `w_BE` from `2 → 8` to watch the route switch from `S→B→E→D` to `S→E→D`. *(Synthetic numbers)*"
            ),
            "eq_hint": "Scrub segment times `9, 2, 9, 14, 11` (all weights stay ≥ 0 so Dijkstra's greedy step holds).",
            "notes": {
                "relax": "Pop the unsettled node with smallest $d(u)$ and relax outgoing links",
                "alt": "Direct link $S\\!\\to\\!E$ (`14 s`) — beats `S→B→E` once `w_SB + w_BE > 14`",
            },
            "play_lbl": "Dijkstra step",
            "route_hdr": "### Shortest Route (`S → D`): `{route}` · **{total:.0f} s**{delta}",
            "delta": "Δ vs prior",
            "step_init": "Init: source `S` at distance `0`, all others `∞`",
            "step_pop": "Step `{k}/{tot}`: settled **`{u}`** (`d={d:.0f} s`) — {relax_txt}",
            "no_relax": "no neighbor improved",
            "tbl_hdr": "| Node | d(v) | Prev | State |",
            "st_cur": "Current",
            "st_set": "Settled",
            "st_fro": "Frontier",
            "st_un": "Unseen",
            "graph_title": "OHT Bay Graph (`S`: Stocker → `D`: Target Tool)",
            "footer": "Source: `or-cards` [examples/08-dijkstra-oht](https://github.com/ie-on-ai/or-cards/tree/main/examples/08-dijkstra-oht) (`model.py`, `VERIFY.md`) · synthetic data · runs in-browser (WASM).",
        },
    }


@app.cell(hide_code=True)
def _():
    lang = mo.ui.radio(options={"한국어": "ko", "English": "en"}, value="한국어", inline=True)
    lang
    return (lang,)


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    mo.md(f"{_t['title']}\n\n{_t['intro']}")
    return


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    _theme = "dark" if mo.app_meta().theme == "dark" else "light"
    w_widget = mo.ui.anywidget(
        TangleLatex(
            latex=(
                r"\begin{aligned}"
                r"d(v) &= \note{relax}{\min_{u}\bigl(d(u) + w_{uv}\bigr)}, \qquad w_{uv} \ge 0 \\"
                r"w_{SB} &= \tangle{wSB},\quad w_{BE} = \tangle{wBE},\quad w_{ED} = \tangle{wED} \\"
                r"w_{SE} &= \note{alt}{\tangle{wSE}},\quad w_{BC} = \tangle{wBC}"
                r"\end{aligned}"
            ),
            parameters={
                "wSB": {"value": 9, "min_value": 1, "max_value": 30, "step": 1, "digits": 0, "color": HANJI["pine"]},
                "wBE": {"value": 2, "min_value": 1, "max_value": 30, "step": 1, "digits": 0, "color": HANJI["pine"]},
                "wED": {"value": 9, "min_value": 1, "max_value": 30, "step": 1, "digits": 0, "color": HANJI["pine"]},
                "wSE": {"value": 14, "min_value": 1, "max_value": 30, "step": 1, "digits": 0, "color": HANJI["amber"]},
                "wBC": {"value": 11, "min_value": 1, "max_value": 30, "step": 1, "digits": 0, "color": HANJI["blue"]},
            },
            notes={
                "relax": {"text": _t["notes"]["relax"], "side": "top", "color": HANJI["blue"]},
                "alt": {"text": _t["notes"]["alt"], "side": "bottom", "color": HANJI["amber"]},
            },
            editor="popover",
            theme=_theme,
        )
    )
    mo.vstack([w_widget, mo.md(f"<small>{_t['eq_hint']}</small>")], gap=0.35)
    return (w_widget,)


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    play = mo.ui.anywidget(
        PlaySlider(value=6, min_value=0, max_value=6, step=1, interval_ms=950, loop=False, width=300)
    )
    mo.hstack([mo.md(f"**{_t['play_lbl']}:**"), play], align="center", gap=1)
    return (play,)


@app.cell(hide_code=True)
def _(lang, play, w_widget):
    _t = COPY[lang.value]
    _v = w_widget.values
    _c = w_widget.committed_values

    def _weights_from(vals: dict) -> dict[tuple[str, str], float]:
        w = dict(DEFAULT_EDGES)
        w[("S", "B")] = float(vals["wSB"])
        w[("B", "E")] = float(vals["wBE"])
        w[("E", "D")] = float(vals["wED"])
        w[("S", "E")] = float(vals["wSE"])
        w[("B", "C")] = float(vals["wBC"])
        return w

    _weights = _weights_from(_v)
    _steps, _path, _total = dijkstra_trace(_weights)
    _, _path0, _total0 = dijkstra_trace(_weights_from(_c))
    _changed = any(abs(_v[k] - _c[k]) > 1e-9 for k in _v)

    _raw_step = int(round(play.value.get("value", 6))) if isinstance(play.value, dict) else 6
    _k = min(max(_raw_step, 0), len(_steps) - 1)
    _snap = _steps[_k]
    _is_final = _k == len(_steps) - 1

    _path_edges = {tuple(sorted((a, b))) for a, b in zip(_path, _path[1:])}
    _relaxed_map = {tuple(sorted((u, v))): imp for u, v, _, _, imp in _snap["relaxed"]}

    _edge_rows = []
    _label_rows = []
    for (_u, _vnode), _w in _weights.items():
        _x1, _y1 = POS[_u]
        _x2, _y2 = POS[_vnode]
        _ekey = tuple(sorted((_u, _vnode)))
        _is_path = _is_final and (_ekey in _path_edges)
        _rel = _relaxed_map.get(_ekey)
        if _is_path:
            _ck, _sw = "pine", 4.0
        elif _rel is True:
            _ck, _sw = "amber", 3.0
        elif _rel is False:
            _ck, _sw = "blue", 2.2
        else:
            _ck, _sw = "muted", 1.8
        _edge_rows.append({"x1": _x1, "y1": _y1, "x2": _x2, "y2": _y2, "ck": _ck, "sw": _sw})

        _dx, _dy = _x2 - _x1, _y2 - _y1
        _L = math.hypot(_dx, _dy) or 1.0
        _nx, _ny = -_dy / _L, _dx / _L
        _off = 0.14 if (_u, _vnode) != ("S", "E") else -0.17
        _label_rows.append({
            "x": 0.5 * (_x1 + _x2) + _nx * _off,
            "y": 0.5 * (_y1 + _y2) + _ny * _off,
            "txt": f"{int(round(_w))}",
            "ck": _ck if (_is_path or _rel is not None) else "ink",
        })

    _node_rows = []
    for _n in NODES:
        _nx, _ny = POS[_n]
        _d = _snap["dist"][_n]
        _d_str = f"d={_d:.0f}" if math.isfinite(_d) else "d=∞"
        if _n == _snap["current"]:
            _fill, _stroke = "amber", "amber"
        elif _n in _snap["settled"]:
            _fill, _stroke = "pine", "pine"
        elif _n in _snap["frontier"]:
            _fill, _stroke = "blue", "blue"
        else:
            _fill, _stroke = "muted", "muted"
        _node_rows.append({
            "name": _n,
            "x": _nx,
            "y": _ny,
            "d_lbl": _d_str,
            "fill": _fill,
            "stroke": _stroke,
            "settled": _n in _snap["settled"],
        })

    _plot = ObservablePlot(
        """
        const rootCls = document.documentElement.classList;
        const bodyCls = document.body.classList;
        const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
        const pick = (k) => palette[k][dark ? "dark" : "light"];
        const bg = dark ? "#1E1C1A" : "#FCFBF7";
        return Plot.plot({
            width,
            height,
            marginLeft: 24,
            marginRight: 24,
            marginTop: 28,
            marginBottom: 24,
            x: { domain: [-0.45, 4.25], axis: null },
            y: { domain: [-0.25, 3.25], axis: null },
            marks: [
                Plot.link(edges, { x1: "x1", y1: "y1", x2: "x2", y2: "y2", stroke: (d) => pick(d.ck), strokeWidth: "sw", strokeOpacity: 0.9 }),
                Plot.text(edgeLabels, { x: "x", y: "y", text: "txt", fill: (d) => pick(d.ck), fontWeight: 700, fontSize: 12 }),
                Plot.dot(nodes, {
                    x: "x", y: "y", r: 19,
                    fill: (d) => d.settled ? pick(d.fill) : bg,
                    stroke: (d) => pick(d.stroke),
                    strokeWidth: 2.6,
                }),
                Plot.text(nodes, {
                    x: "x", y: "y", text: "name",
                    fill: (d) => d.settled ? "white" : pick(d.stroke),
                    fontWeight: 700, fontSize: 14,
                }),
                Plot.text(nodes, {
                    x: "x", y: "y", text: "d_lbl", dy: -26,
                    fill: (d) => pick(d.stroke), fontWeight: 700, fontSize: 11.5,
                }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": mo.app_meta().theme == "dark",
            "edges": _edge_rows,
            "edgeLabels": _label_rows,
            "nodes": _node_rows,
        },
        width=500,
        height=350,
    )

    _dz = _total - _total0
    _delta_txt = f" ({_t['delta']}: {_dz:+.0f} s)" if _changed else ""
    if _k == 0:
        _step_line = _t["step_init"]
    else:
        _imp_parts = [f"{v}: {old:.0f}→{new:.0f}" if math.isfinite(old) else f"{v}: ∞→{new:.0f}" for _, v, old, new, imp in _snap["relaxed"] if imp]
        _relax_txt = ", ".join(_imp_parts) if _imp_parts else _t["no_relax"]
        _u = _snap["current"]
        _step_line = _t["step_pop"].format(k=_k, tot=len(_steps) - 1, u=_u, d=_snap["dist"][_u], relax_txt=_relax_txt)

    _tbl_rows = []
    for _n in NODES:
        _d = _snap["dist"][_n]
        _d_txt = f"{_d:.0f} s" if math.isfinite(_d) else "∞"
        _p_txt = _snap["prev"][_n] or "—"
        if _n == _snap["current"]:
            _st = _t["st_cur"]
        elif _n in _snap["settled"]:
            _st = _t["st_set"]
        elif _n in _snap["frontier"]:
            _st = _t["st_fro"]
        else:
            _st = _t["st_un"]
        _tbl_rows.append(f"| `{_n}` | {_d_txt} | {_p_txt} | {_st} |")

    _summary_md = "\n".join([
        _t["route_hdr"].format(route=" → ".join(_path), total=_total, delta=_delta_txt),
        _step_line,
        "",
        _t["tbl_hdr"],
        "|---|---:|---|---|",
        *_tbl_rows,
    ])

    mo.hstack(
        [mo.vstack([mo.md(f"**{_t['graph_title']}**"), _plot], gap=0.25), mo.md(_summary_md)],
        align="start",
        gap=1.4,
        widths=[0.54, 0.46],
    )
    return


@app.cell(hide_code=True)
def _(lang):
    mo.md(f"<small>{COPY[lang.value]['footer']}</small>")
    return


if __name__ == "__main__":
    app.run()
