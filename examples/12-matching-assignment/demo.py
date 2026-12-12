# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 12 interactive WASM demo: bipartite matching, greedy lock-in, augmenting-path steps, and Hall bottlenecks."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    from collections import deque

    import marimo as mo
    from wigglystuff import PlaySlider

    JOBS = [0, 1, 2, 3]
    MACHINES = [4, 5, 6, 7]
    DEFAULT_EDGES = [(0, 4), (0, 5), (1, 4), (2, 5), (2, 6), (3, 6), (3, 7)]

    PRESETS = {
        "baseline": set(DEFAULT_EDGES),
        "hall_bottleneck": {(0, 4), (1, 4), (2, 5), (2, 6), (3, 6), (3, 7)},
        "three_share_one": {(0, 4), (1, 4), (2, 4), (3, 6), (3, 7)},
    }

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "crimson": {"light": "#B52B2B", "dark": "#F27979"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
        "surface": {"light": "#FCFBF7", "dark": "#252320"},
        "hairline": {"light": "#D6D2C6", "dark": "#3E3A38"},
    }

    def solve_greedy(edges: list[tuple[int, int]]) -> dict[int, int]:
        """First-come greedy assignment: jobs 0..3 pick lowest free capable machine."""
        adj: dict[int, list[int]] = {j: [] for j in JOBS}
        for u, v in sorted(edges):
            adj[u].append(v)
        matching: dict[int, int] = {}
        used: set[int] = set()
        for j in JOBS:
            for m in adj[j]:
                if m not in used:
                    matching[j] = m
                    used.add(m)
                    break
        return matching

    def _find_aug_path(edges: list[tuple[int, int]], matching: dict[int, int]) -> list[tuple[int, int]] | None:
        """Shortest augmenting path from an unmatched job to an unmatched machine via BFS."""
        adj: dict[int, list[int]] = {j: [] for j in JOBS}
        for u, v in sorted(edges):
            adj[u].append(v)
        rev = {m: j for j, m in matching.items()}
        free_jobs = [j for j in JOBS if j not in matching]
        for start in free_jobs:
            parent_m: dict[int, int] = {}
            q = deque([start])
            visited_jobs = {start}
            target_m = None
            while q and target_m is None:
                j = q.popleft()
                for m in adj[j]:
                    if m in parent_m:
                        continue
                    parent_m[m] = j
                    if m not in rev:
                        target_m = m
                        break
                    nxt_j = rev[m]
                    if nxt_j not in visited_jobs:
                        visited_jobs.add(nxt_j)
                        q.append(nxt_j)
            if target_m is not None:
                path_edges: list[tuple[int, int]] = []
                cur_m: int | None = target_m
                while cur_m is not None:
                    cur_j = parent_m[cur_m]
                    path_edges.append((cur_j, cur_m))
                    prev_m = matching.get(cur_j)
                    if prev_m is None:
                        cur_m = None
                    else:
                        path_edges.append((cur_j, prev_m))
                        cur_m = prev_m
                path_edges.reverse()
                return path_edges
        return None

    def trace_augmenting(edges: list[tuple[int, int]]) -> list[dict]:
        """Start from naive greedy matching (step 0) and apply augmenting paths until maximum."""
        cur = solve_greedy(edges)
        steps = [{"step": 0, "matching": dict(cur), "path_edges": [], "added": [], "removed": []}]
        while True:
            path = _find_aug_path(edges, cur)
            if not path:
                break
            added = [path[i] for i in range(0, len(path), 2)]
            removed = [path[i] for i in range(1, len(path), 2)]
            for u, _ in removed:
                cur.pop(u, None)
            for u, v in added:
                cur[u] = v
            steps.append({
                "step": len(steps),
                "matching": dict(cur),
                "path_edges": path,
                "added": added,
                "removed": removed,
            })
        return steps

    def find_hall_witness(edges: list[tuple[int, int]], matching: dict[int, int]) -> tuple[list[int], list[int]]:
        """Return alternating-tree Hall certificate (S_jobs, N_machines) with |N(S)| < |S| when incomplete."""
        adj: dict[int, list[int]] = {j: [] for j in JOBS}
        for u, v in sorted(edges):
            adj[u].append(v)
        rev = {m: j for j, m in matching.items()}
        free_jobs = [j for j in JOBS if j not in matching]
        if not free_jobs:
            return [], []
        s_jobs: set[int] = set(free_jobs)
        n_machines: set[int] = set()
        q = deque(free_jobs)
        while q:
            j = q.popleft()
            for m in adj[j]:
                if m not in n_machines:
                    n_machines.add(m)
                    if m in rev and rev[m] not in s_jobs:
                        s_jobs.add(rev[m])
                        q.append(rev[m])
        return sorted(s_jobs), sorted(n_machines)

    def render_bipartite_svg(
        edges: list[tuple[int, int]],
        matching: dict[int, int],
        path_edges: list[tuple[int, int]],
        hall_jobs: list[int],
        hall_machines: list[int],
        is_dark: bool,
        t: dict,
    ) -> str:
        """Render clean Hanji SVG of jobs J0..J3 -> machines M4..M7 with augmenting/Hall highlights."""
        pal = {k: v["dark" if is_dark else "light"] for k, v in HANJI.items()}
        matched_set = set(matching.items())
        path_set = set(path_edges)
        hall_j_set = set(hall_jobs)
        hall_m_set = set(hall_machines)

        jy = {j: 52 + idx * 66 for idx, j in enumerate(JOBS)}
        my = {m: 52 + idx * 66 for idx, m in enumerate(MACHINES)}
        x_j, x_m = 130, 390

        svg_edges: list[str] = []
        for j, m in sorted(edges):
            if (j, m) in path_set:
                stroke = pal["amber"]
                sw = 3.2
                dash = ' stroke-dasharray="6,4"' if (j, m) not in matched_set else ""
                op = 0.95
            elif (j, m) in matched_set:
                stroke = pal["blue"]
                sw = 4.0
                dash = ""
                op = 0.95
            elif hall_j_set and j in hall_j_set and m in hall_m_set:
                stroke = pal["crimson"]
                sw = 2.0
                dash = ' stroke-dasharray="4,3"'
                op = 0.75
            else:
                stroke = pal["hairline"]
                sw = 1.6
                dash = ""
                op = 0.9
            svg_edges.append(
                f'<line x1="{x_j + 24}" y1="{jy[j]}" x2="{x_m - 24}" y2="{my[m]}" '
                f'stroke="{stroke}" stroke-width="{sw}" opacity="{op}"{dash} />'
            )

        svg_nodes: list[str] = []
        for j in JOBS:
            is_matched = j in matching
            is_hall = j in hall_j_set
            fill = pal["crimson"] if is_hall else (pal["blue"] if is_matched else pal["surface"])
            stroke = pal["crimson"] if is_hall else (pal["blue"] if is_matched else pal["amber"])
            txt = "#FFFFFF" if (is_matched or is_hall) else pal["ink"]
            sub_lbl = t["job_tag"].format(j=j)
            svg_nodes.append(
                f'<circle cx="{x_j}" cy="{jy[j]}" r="21" fill="{fill}" stroke="{stroke}" stroke-width="2.5" />'
                f'<text x="{x_j}" y="{jy[j] + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="{txt}">J{j}</text>'
                f'<text x="{x_j - 34}" y="{jy[j] + 4}" text-anchor="end" font-size="11.5" fill="{pal["muted"]}">{sub_lbl}</text>'
            )

        rev = {m: j for j, m in matching.items()}
        for m in MACHINES:
            is_matched = m in rev
            is_hall = m in hall_m_set
            fill = pal["crimson"] if is_hall else (pal["pine"] if is_matched else pal["surface"])
            stroke = pal["crimson"] if is_hall else (pal["pine"] if is_matched else pal["muted"])
            txt = "#FFFFFF" if (is_matched or is_hall) else pal["ink"]
            sub_lbl = t["mach_tag"].format(m=m)
            svg_nodes.append(
                f'<circle cx="{x_m}" cy="{my[m]}" r="21" fill="{fill}" stroke="{stroke}" stroke-width="2.5" />'
                f'<text x="{x_m}" y="{my[m] + 4}" text-anchor="middle" font-size="13" font-weight="700" fill="{txt}">M{m}</text>'
                f'<text x="{x_m + 34}" y="{my[m] + 4}" text-anchor="start" font-size="11.5" fill="{pal["muted"]}">{sub_lbl}</text>'
            )

        return (
            f'<svg viewBox="0 0 520 300" style="width:100%;max-width:520px;background:{pal["surface"]};'
            f'border:1px solid {pal["hairline"]};border-radius:10px;font-family:system-ui,sans-serif">'
            f'{"".join(svg_edges)}{"".join(svg_nodes)}</svg>'
        )

    def verify_baseline() -> None:
        """Confirm greedy vs maximum matching matches examples/12-matching-assignment/output.txt."""
        g = solve_greedy(DEFAULT_EDGES)
        assert g == {0: 4, 2: 5, 3: 6}
        trace = trace_augmenting(DEFAULT_EDGES)
        assert len(trace) == 2
        assert sorted(trace[-1]["matching"].items()) == [(0, 5), (1, 4), (2, 6), (3, 7)]

        edges_hall = sorted(PRESETS["hall_bottleneck"])
        t_hall = trace_augmenting(edges_hall)
        assert len(t_hall[-1]["matching"]) == 3
        s_j, n_m = find_hall_witness(edges_hall, t_hall[-1]["matching"])
        assert s_j == [0, 1] and n_m == [4]

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 12. 이분 매칭(Bipartite Matching): 선착순 탐욕 배정의 함정과 증가 경로",
            "intro": (
                "작업 $J_0\\dots J_3$마다 실행 가능한 설비 $M_4\\dots M_7$을 체크박스로 켜고 끄며 **단계 슬라이더**를 움직여 보세요. "
                "선착순 탐욕(Greedy) 배정은 `J0`이 `M4`를 선점해 `3개`만 배치하고 멈추지만, **증가 경로(augmenting path)** 한 번으로 `4개` 전부를 배치할 수 있습니다. *(가상 수치)*"
            ),
            "preset_lbl": "예제 구성",
            "presets": {
                "기본 예제 (선착순 3 vs 최대 4)": "baseline",
                "(J0, M5) 제거 — Hall 병목 (최대 3)": "hall_bottleneck",
                "M4 독점 병목 (최대 2)": "three_share_one",
            },
            "grid_hdr": "**가능 조합 표 (`J × M` 체크)**",
            "graph_hdr": "**이분 그래프 & 배정 상태**",
            "play_lbl": "증가 경로 단계",
            "job_tag": "작업 {j}",
            "mach_tag": "설비 {m}",
            "hdr_stat": "### 현재 단계 (`{k}/{tot}`): **`{cur_n}/4`**대 배치 (선착순 `{g_n}/4` vs 최대 **`{opt_n}/4`**)",
            "step0_msg": "- **단계 0 (선착순 Greedy):** 배정 `{pairs}` — `{left}`이 남고도 앞 배정 때문에 멈춥니다.",
            "step_aug_msg": "- **단계 {k} (증가 경로 재조정):** 경로 `{chain}`을 따라 뒤집어 `1`건을 추가했습니다.",
            "done_msg": "- **최대 매칭 달성:** 4개 작업 모두 겹치지 않는 설비에 배정되었습니다 (`{pairs}`).",
            "hall_msg": "- **Hall의 병목 정리 발동:** 작업 집합 `S = {S}`이 공유하는 가능 설비가 `N(S) = {N}`뿐이므로(`|N(S)| = {n_cnt} < |S| = {s_cnt}`), 어떤 알고리즘으로도 4개 전부는 불가능합니다.",
            "legend": "**범례:** 파랑 굵은 선 = 현재 배정 · 주황 점선/실선 = 증가 경로 · 빨강 = Hall 병목 집합",
            "footer": "출처: `or-cards` [examples/12-matching-assignment](https://github.com/ie-on-ai/or-cards/tree/main/examples/12-matching-assignment) (`model.py`, `VERIFY.md`) · 합성 데이터 · 브라우저(WASM) 실행.",
        },
        "en": {
            "title": "# Card 12. Bipartite Matching: Greedy Lock-In, Augmenting Paths & Hall's Bottleneck",
            "intro": (
                "Toggle allowed `(Job, Machine)` pairs in the capability grid and scrub the **Augmenting-path step** slider. "
                "Naive first-come greedy puts `J0` on `M4` and stalls at `3/4`, whereas flipping along a single **augmenting path** frees `M4` and places all `4/4` jobs. *(Synthetic)*"
            ),
            "preset_lbl": "Preset",
            "presets": {
                "Baseline (Greedy 3 vs Max 4)": "baseline",
                "Drop (J0, M5) — Hall bottleneck (Max 3)": "hall_bottleneck",
                "Shared M4 bottleneck (Max 2)": "three_share_one",
            },
            "grid_hdr": "**Capability Matrix (`J × M` toggle)**",
            "graph_hdr": "**Bipartite Graph & Matching State**",
            "play_lbl": "Augmenting-path step",
            "job_tag": "Job {j}",
            "mach_tag": "Mach {m}",
            "hdr_stat": "### Step `{k}/{tot}`: **`{cur_n}/4`** placed (Greedy `{g_n}/4` vs Max **`{opt_n}/4`**)",
            "step0_msg": "- **Step 0 (Naive Greedy):** placed `{pairs}` — `{left}` stranded even though an overall 4-job reassignment may exist.",
            "step_aug_msg": "- **Step {k} (Augmenting-path flip):** reassigned along `{chain}` to gain `+1` job.",
            "done_msg": "- **Maximum matching complete:** `{pairs}`.",
            "hall_msg": "- **Hall's Marriage Theorem witness:** subset `S = {S}` shares only `N(S) = {N}` (`|N(S)| = {n_cnt} < |S| = {s_cnt}`) — mathematically proves no 4-job matching exists.",
            "legend": "**Legend:** blue solid = matched pair · amber = active augmenting path · crimson = Hall bottleneck witness",
            "footer": "Source: `or-cards` [examples/12-matching-assignment](https://github.com/ie-on-ai/or-cards/tree/main/examples/12-matching-assignment) (`model.py`, `VERIFY.md`) · synthetic data · runs in-browser (WASM).",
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
    _keys = list(_t["presets"].keys())
    preset = mo.ui.radio(options=_t["presets"], value=_keys[0], label=_t["preset_lbl"], inline=True)
    preset
    return (preset,)


@app.cell(hide_code=True)
def _(preset):
    _edge_set = PRESETS[preset.value]
    checks = mo.ui.dictionary(
        {
            f"{j}-{m}": mo.ui.checkbox(value=(j, m) in _edge_set, label=f"J{j}→M{m}")
            for j in JOBS
            for m in MACHINES
        }
    )
    return (checks,)


@app.cell(hide_code=True)
def _(checks):
    edges = [(j, m) for j in JOBS for m in MACHINES if checks.value[f"{j}-{m}"]]
    trace = trace_augmenting(edges)
    play = mo.ui.anywidget(
        PlaySlider(
            value=len(trace) - 1,
            min_value=0,
            max_value=max(1, len(trace) - 1),
            step=1,
            interval_ms=950,
            loop=False,
            width=290,
        )
    )
    return edges, play, trace


@app.cell(hide_code=True)
def _(checks, edges, lang, play, trace):
    _t = COPY[lang.value]
    _step_idx = min(int(round(play.value.get("value", len(trace) - 1))), len(trace) - 1)
    _st = trace[_step_idx]
    _m_cur = _st["matching"]
    _g_n = len(trace[0]["matching"])
    _opt_n = len(trace[-1]["matching"])

    _hall_j, _hall_m = ([], [])
    if _step_idx == len(trace) - 1 and _opt_n < len(JOBS):
        _hall_j, _hall_m = find_hall_witness(edges, _m_cur)

    _is_dark = mo.app_meta().theme == "dark"
    _svg = render_bipartite_svg(edges, _m_cur, _st["path_edges"], _hall_j, _hall_m, _is_dark, _t)

    _grid_box = mo.vstack(
        [
            mo.md(_t["grid_hdr"]),
            *[mo.hstack([checks.elements[f"{j}-{m}"] for m in MACHINES], gap=0.45) for j in JOBS],
            mo.hstack([mo.md(f"**{_t['play_lbl']}:**"), play], align="center", gap=0.6),
        ],
        gap=0.4,
    )
    _graph_box = mo.vstack([mo.md(_t["graph_hdr"]), mo.Html(_svg)], gap=0.35)

    _pairs_str = ", ".join(f"(J{j}→M{m})" for j, m in sorted(_m_cur.items())) or "∅"
    _left_jobs = ", ".join(f"J{j}" for j in JOBS if j not in _m_cur) or "—"
    _lines = [_t["hdr_stat"].format(k=_step_idx, tot=len(trace) - 1, cur_n=len(_m_cur), g_n=_g_n, opt_n=_opt_n)]
    if _step_idx == 0:
        _lines.append(_t["step0_msg"].format(pairs=_pairs_str, left=_left_jobs))
    else:
        _chain = " → ".join(f"J{u}–M{v}" for u, v in _st["path_edges"])
        _lines.append(_t["step_aug_msg"].format(k=_step_idx, chain=_chain))
    if _step_idx == len(trace) - 1 and _opt_n == len(JOBS):
        _lines.append(_t["done_msg"].format(pairs=_pairs_str))
    if _hall_j:
        _s_txt = "{" + ", ".join(f"J{j}" for j in _hall_j) + "}"
        _n_txt = "{" + ", ".join(f"M{m}" for m in _hall_m) + "}" if _hall_m else "∅"
        _lines.append(_t["hall_msg"].format(S=_s_txt, N=_n_txt, n_cnt=len(_hall_m), s_cnt=len(_hall_j)))
    _lines.append(_t["legend"])

    _layout = mo.hstack([_grid_box, _graph_box], align="start", gap=1.3)
    mo.vstack([_layout, mo.md("\n".join(_lines))], gap=0.75)
    return


@app.cell(hide_code=True)
def _(lang):
    mo.md(f"<small>{COPY[lang.value]['footer']}</small>")
    return


if __name__ == "__main__":
    app.run()
