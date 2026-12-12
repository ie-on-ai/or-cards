# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "scipy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 11 interactive WASM demo: Max-Flow / Min-Cut augmenting paths and bottleneck migration."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    from collections import deque
    import math

    import marimo as mo
    from wigglystuff import ObservablePlot, PlaySlider, TangleLatex

    NODES = (0, 1, 2, 3, 4)
    POS = {
        0: (0.0, 1.5),
        1: (1.5, 2.5),
        2: (1.5, 0.5),
        3: (3.0, 1.5),
        4: (4.5, 1.5),
    }
    ARCS = ((0, 1), (0, 2), (1, 2), (1, 3), (2, 3), (3, 4))
    DEFAULT_CAPS = {
        (0, 1): 10,
        (0, 2): 5,
        (1, 2): 3,
        (1, 3): 8,
        (2, 3): 7,
        (3, 4): 12,
    }

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def edmonds_karp_trace(caps: dict[tuple[int, int], int], source: int = 0, sink: int = 4):
        """Run Edmonds-Karp BFS max-flow and record augmenting-path steps plus final min-cut (S, T)."""
        adj: dict[int, set[int]] = {n: set() for n in NODES}
        res: dict[tuple[int, int], int] = {}
        flow: dict[tuple[int, int], int] = {e: 0 for e in ARCS}
        for u, v in ARCS:
            adj[u].add(v)
            adj[v].add(u)
            res[(u, v)] = int(caps[(u, v)])
            res[(v, u)] = 0

        steps = [{
            "step": 0,
            "path": None,
            "delta": 0,
            "total_flow": 0,
            "flows": dict(flow),
        }]
        total = 0

        while True:
            parent: dict[int, int | None] = {source: None}
            q = deque([source])
            while q and sink not in parent:
                u = q.popleft()
                for v in sorted(adj[u]):
                    if v not in parent and res.get((u, v), 0) > 0:
                        parent[v] = u
                        q.append(v)
            if sink not in parent:
                break

            path = []
            cur: int | None = sink
            while cur is not None:
                path.append(cur)
                cur = parent[cur]
            path.reverse()

            delta = min(res[(u, v)] for u, v in zip(path, path[1:]))
            for u, v in zip(path, path[1:]):
                res[(u, v)] -= delta
                res[(v, u)] += delta
                if (u, v) in flow:
                    flow[(u, v)] += delta
                else:
                    flow[(v, u)] -= delta
            total += delta
            steps.append({
                "step": len(steps),
                "path": path,
                "delta": delta,
                "total_flow": total,
                "flows": dict(flow),
            })

        reachable: set[int] = {source}
        q = deque([source])
        while q:
            u = q.popleft()
            for v in sorted(adj[u]):
                if v not in reachable and res.get((u, v), 0) > 0:
                    reachable.add(v)
                    q.append(v)

        t_side = set(NODES) - reachable
        cut_edges = [(u, v) for (u, v) in ARCS if u in reachable and v in t_side]
        cut_val = sum(int(caps[e]) for e in cut_edges)
        return steps, total, cut_val, reachable, t_side, cut_edges

    def verify_baseline() -> None:
        """Guard that default capacities match Card 11 output.txt and test bottleneck shift."""
        steps, mf, mc, S, T, cut_edges = edmonds_karp_trace(DEFAULT_CAPS)
        assert mf == mc == 12
        assert S == {0, 1, 2, 3} and T == {4}
        assert cut_edges == [(3, 4)]
        final_flows = steps[-1]["flows"]
        for mid in (1, 2, 3):
            inflow = sum(final_flows[e] for e in ARCS if e[1] == mid)
            outflow = sum(final_flows[e] for e in ARCS if e[0] == mid)
            assert inflow == outflow

        caps_up = dict(DEFAULT_CAPS)
        caps_up[(3, 4)] = 18
        _, mf2, mc2, S2, _, cut2 = edmonds_karp_trace(caps_up)
        assert mf2 == mc2 == 15
        assert (3, 4) not in cut2 and S2 == {0}

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 11. Max-Flow / Min-Cut: 병목 구간 찾기와 증강 경로",
            "intro": (
                "수식의 구간 용량(wafers/h)을 **드래그해** 라인 병목이 어떻게 이동하는지 보고, 재생 슬라이더로 **증강 경로(augmenting path)**가 채워지는 순서를 확인하세요. "
                "예: `c_34`를 `12 → 18`로 키우면 병목(min-cut)이 `3→4`에서 상류(`0→1, 0→2`)로 옮겨갑니다. *(가상 수치)*"
            ),
            "eq_hint": "예: 마지막 구간 `c_34 = 12`를 `18`로 드래그하면 최대 유량이 `15`에서 상류 병목에 막힙니다.",
            "notes": {
                "thm": "Max-Flow = Min-Cut 정리: 보낼 수 있는 최대 유량은 최소 절단 용량과 항상 같습니다",
                "bn": "기본 병목 구간 $3\\!\\to\\!4$ (`12`) — 이 값을 키우면 병목이 상류로 이동합니다",
            },
            "play_lbl": "증강 경로(Edmonds-Karp) 단계",
            "net_title": "라인 네트워크 (`0`: Stocker → `4`: Line, 라벨: `유량/용량`)",
            "hdr_thm": "### Max-Flow = `{mf}` wafers/h  ·  Min-Cut = `{mc}` wafers/h{delta}",
            "delta": "직전 대비",
            "cut_line": "**최소 절단(Min-Cut):** `S = {S}`, `T = {T}` · 병목 링크: {links}",
            "step_init": "초기 상태 (단계 `0/{tot}`): 모든 구간 유량 `0`",
            "step_aug": "단계 `{k}/{tot}`: 경로 `{path}`로 **`+{d}`** 증강 → 누적 유량 **`{tot_f}`**",
            "cons_ok": "중간 노드(`1, 2, 3`) 유량 보존(in = out) 확인 완료",
            "node_names": {0: "0 (Stocker)", 1: "1", 2: "2", 3: "3", 4: "4 (Line)"},
            "footer": "출처: `or-cards` [examples/11-maxflow-line-capacity](https://github.com/ie-on-ai/or-cards/tree/main/examples/11-maxflow-line-capacity) (`model.py`, `VERIFY.md`) · 합성 데이터 · 브라우저(WASM) 실행.",
        },
        "en": {
            "title": "# Card 11. Max-Flow / Min-Cut: Augmenting Paths & Bottleneck Migration",
            "intro": (
                "**Drag link capacities** (wafers/h) to watch the min-cut bottleneck move, and use the slider to step through Edmonds-Karp augmenting paths. "
                "Try dragging `c_34` from `12 → 18` to see the bottleneck migrate upstream to `0→1` and `0→2`. *(Synthetic numbers)*"
            ),
            "eq_hint": "Try scrubbing `c_34 = 12` up to `18`: max flow rises to `15`, then upstream links become the min-cut.",
            "notes": {
                "thm": "Max-Flow Min-Cut Theorem: maximum throughput always equals minimum cut capacity",
                "bn": "Baseline bottleneck link $3\\!\\to\\!4$ (`12`) — raise it to push the bottleneck upstream",
            },
            "play_lbl": "Augmenting-path step",
            "net_title": "Line Network (`0`: Stocker → `4`: Line, label: `flow/cap`)",
            "hdr_thm": "### Max-Flow = `{mf}` wafers/h  ·  Min-Cut = `{mc}` wafers/h{delta}",
            "delta": "Δ vs prior",
            "cut_line": "**Min-Cut:** `S = {S}`, `T = {T}` · Bottleneck links: {links}",
            "step_init": "Initial state (step `0/{tot}`): zero flow on all arcs",
            "step_aug": "Step `{k}/{tot}`: pushed **`+{d}`** along `{path}` → total flow **`{tot_f}`**",
            "cons_ok": "Flow conservation verified at intermediate nodes `1, 2, 3` (in = out)",
            "node_names": {0: "0 (Stocker)", 1: "1", 2: "2", 3: "3", 4: "4 (Line)"},
            "footer": "Source: `or-cards` [examples/11-maxflow-line-capacity](https://github.com/ie-on-ai/or-cards/tree/main/examples/11-maxflow-line-capacity) (`model.py`, `VERIFY.md`) · synthetic data · runs in-browser (WASM).",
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
    cap_widget = mo.ui.anywidget(
        TangleLatex(
            latex=(
                r"\begin{aligned}"
                r"\max_{f}\ \sum_{(0,v)} f_{0v} &\ =\ \note{thm}{\min_{S \ni 0,\, T \ni 4}\ \sum_{u \in S,\, v \in T} c_{uv}} \\"
                r"c_{01}=\tangle{c01},\quad c_{02}&=\tangle{c02},\quad c_{12}=\tangle{c12} \\"
                r"c_{13}=\tangle{c13},\quad c_{23}&=\tangle{c23},\quad c_{34}=\note{bn}{\tangle{c34}}"
                r"\end{aligned}"
            ),
            parameters={
                "c01": {"value": 10, "min_value": 0, "max_value": 25, "step": 1, "digits": 0, "color": HANJI["blue"]},
                "c02": {"value": 5, "min_value": 0, "max_value": 25, "step": 1, "digits": 0, "color": HANJI["blue"]},
                "c12": {"value": 3, "min_value": 0, "max_value": 25, "step": 1, "digits": 0, "color": HANJI["blue"]},
                "c13": {"value": 8, "min_value": 0, "max_value": 25, "step": 1, "digits": 0, "color": HANJI["blue"]},
                "c23": {"value": 7, "min_value": 0, "max_value": 25, "step": 1, "digits": 0, "color": HANJI["blue"]},
                "c34": {"value": 12, "min_value": 0, "max_value": 25, "step": 1, "digits": 0, "color": HANJI["amber"]},
            },
            notes={
                "thm": {"text": _t["notes"]["thm"], "side": "top", "color": HANJI["plum"]},
                "bn": {"text": _t["notes"]["bn"], "side": "bottom", "color": HANJI["amber"]},
            },
            editor="popover",
            theme=_theme,
        )
    )
    mo.vstack([cap_widget, mo.md(f"<small>{_t['eq_hint']}</small>")], gap=0.35)
    return (cap_widget,)


@app.cell(hide_code=True)
def _(lang):
    _t = COPY[lang.value]
    play = mo.ui.anywidget(
        PlaySlider(value=5, min_value=0, max_value=5, step=1, interval_ms=950, loop=False, width=300)
    )
    mo.hstack([mo.md(f"**{_t['play_lbl']}:**"), play], align="center", gap=1)
    return (play,)


@app.cell(hide_code=True)
def _(cap_widget, lang, play):
    _t = COPY[lang.value]
    _v = cap_widget.values
    _c = cap_widget.committed_values

    def _caps_from(vals: dict) -> dict[tuple[int, int], int]:
        return {
            (0, 1): int(round(vals["c01"])),
            (0, 2): int(round(vals["c02"])),
            (1, 2): int(round(vals["c12"])),
            (1, 3): int(round(vals["c13"])),
            (2, 3): int(round(vals["c23"])),
            (3, 4): int(round(vals["c34"])),
        }

    _caps = _caps_from(_v)
    _steps, _mf, _mc, _S, _T, _cut_edges = edmonds_karp_trace(_caps)
    _, _mf0, _, _, _, _ = edmonds_karp_trace(_caps_from(_c))
    _changed = any(abs(_v[k] - _c[k]) > 1e-9 for k in _v)

    _raw_step = int(round(play.value.get("value", 5))) if isinstance(play.value, dict) else 5
    _k = min(max(_raw_step, 0), len(_steps) - 1)
    _snap = _steps[_k]
    _is_final = _k == len(_steps) - 1

    _aug_edges: set[tuple[int, int]] = set()
    if _snap["path"]:
        _p = _snap["path"]
        _aug_edges = {(u, v) for u, v in zip(_p, _p[1:])} | {(v, u) for u, v in zip(_p, _p[1:])}
    _cut_set = set(_cut_edges)

    _arc_rows = []
    _lbl_rows = []
    for _e in ARCS:
        _u, _vn = _e
        _x1, _y1 = POS[_u]
        _x2, _y2 = POS[_vn]
        _dx, _dy = _x2 - _x1, _y2 - _y1
        _L = math.hypot(_dx, _dy) or 1.0
        _ux, _uy = _dx / _L, _dy / _L
        _sx1, _sy1 = _x1 + 0.24 * _ux, _y1 + 0.24 * _uy
        _sx2, _sy2 = _x2 - 0.30 * _ux, _y2 - 0.30 * _uy

        _fl = _snap["flows"][_e]
        _cp = _caps[_e]
        _is_cut = _is_final and (_e in _cut_set)
        _is_aug = _e in _aug_edges
        if _is_cut:
            _ck, _sw = "plum", 4.0
        elif _is_aug and not _is_final:
            _ck, _sw = "pine", 3.6
        elif _cp > 0 and _fl == _cp:
            _ck, _sw = "amber", 2.8
        elif _fl > 0:
            _ck, _sw = "blue", 2.6
        else:
            _ck, _sw = "muted", 1.8

        _arc_rows.append({"x1": _sx1, "y1": _sy1, "x2": _sx2, "y2": _sy2, "ck": _ck, "sw": _sw})
        _nx, _ny = -_uy, _ux
        _off = -0.22 if _e == (1, 2) else 0.16
        _lbl_rows.append({
            "x": 0.5 * (_x1 + _x2) + _nx * _off,
            "y": 0.5 * (_y1 + _y2) + _ny * _off,
            "txt": f"{_fl}/{_cp}",
            "ck": _ck if (_is_cut or _fl > 0) else "ink",
        })

    _node_rows = []
    for _n in NODES:
        _nx, _ny = POS[_n]
        _in_t = _is_final and (_n in _T)
        _ck = "plum" if _in_t else "blue"
        _node_rows.append({
            "id": str(_n),
            "label": _t["node_names"][_n],
            "x": _nx,
            "y": _ny,
            "ck": _ck,
            "dy": -26 if _n in (0, 1, 4) else 28,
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
            marginBottom: 28,
            x: { domain: [-0.45, 4.95], axis: null },
            y: { domain: [-0.05, 3.05], axis: null },
            marks: [
                Plot.link(arcs, { x1: "x1", y1: "y1", x2: "x2", y2: "y2", stroke: (d) => pick(d.ck), strokeWidth: "sw", markerEnd: "arrow" }),
                Plot.text(labels, { x: "x", y: "y", text: "txt", fill: (d) => pick(d.ck), fontWeight: 700, fontSize: 12 }),
                Plot.dot(nodes, { x: "x", y: "y", r: 19, fill: bg, stroke: (d) => pick(d.ck), strokeWidth: 2.8 }),
                Plot.text(nodes, { x: "x", y: "y", text: "id", fill: (d) => pick(d.ck), fontWeight: 700, fontSize: 14 }),
                Plot.text(nodes, { x: "x", y: "y", text: "label", dy: "dy", fill: (d) => pick(d.ck), fontWeight: 600, fontSize: 11 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": mo.app_meta().theme == "dark",
            "arcs": _arc_rows,
            "labels": _lbl_rows,
            "nodes": _node_rows,
        },
        width=500,
        height=340,
    )

    _dmf = _mf - _mf0
    _delta_txt = f" ({_t['delta']}: {_dmf:+d})" if _changed else ""
    _cut_links = ", ".join(f"`{u}→{v}` ({_caps[(u, v)]})" for u, v in _cut_edges) or "—"
    _step_lines = []
    for _st in _steps[: _k + 1]:
        if _st["step"] == 0:
            _step_lines.append("- " + _t["step_init"].format(tot=len(_steps) - 1))
        else:
            _p_str = "→".join(str(x) for x in _st["path"])
            _step_lines.append(
                "- " + _t["step_aug"].format(k=_st["step"], tot=len(_steps) - 1, path=_p_str, d=_st["delta"], tot_f=_st["total_flow"])
            )

    _summary_md = "\n".join([
        _t["hdr_thm"].format(mf=_mf, mc=_mc, delta=_delta_txt),
        _t["cut_line"].format(S=sorted(_S), T=sorted(_T), links=_cut_links),
        "",
        *(_step_lines),
        "",
        f"<small>{_t['cons_ok']}</small>",
    ])

    mo.hstack(
        [mo.vstack([mo.md(f"**{_t['net_title']}**"), _plot], gap=0.25), mo.md(_summary_md)],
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
