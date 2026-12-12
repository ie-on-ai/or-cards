# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "marimo>=0.26.0",
#     "numpy",
#     "scipy",
#     "wigglystuff==0.6.3",
# ]
# ///
"""Card 18 interactive WASM demo: M/M/1 hockey-stick curve, Little's Law FormulaDAG, and FIFO vs SJF quartiles."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="medium")

with app.setup:
    import heapq
    import math
    import random

    import marimo as mo
    import numpy as np
    from scipy import integrate
    from wigglystuff import FormulaDAG, ObservablePlot

    HANJI = {
        "blue": {"light": "#23438E", "dark": "#5C8CFF"},
        "amber": {"light": "#C25609", "dark": "#FEA413"},
        "pine": {"light": "#147A68", "dark": "#5ED5BD"},
        "plum": {"light": "#A23B78", "dark": "#F08BC2"},
        "muted": {"light": "#6E675F", "dark": "#9A928A"},
        "ink": {"light": "#1E1C1A", "dark": "#DCD8D4"},
    }

    def sjf_theory(lam: float, mu: float) -> float:
        """Phipps/Schrage non-preemptive SJF mean queue wait for M/M/1."""
        if lam >= mu:
            return float("inf")
        num = lam / (mu ** 2)

        def integrand(x: float) -> float:
            rho_x = lam * (1.0 / mu - (x + 1.0 / mu) * math.exp(-mu * x))
            return mu * math.exp(-mu * x) / ((1.0 - rho_x) ** 2)

        val, _ = integrate.quad(integrand, 0.0, np.inf)
        return float(num * val)

    # Precompute dimensionless unit-rate (lam=1) curve so scrubbing stays instant in WASM.
    RHO_GRID = sorted({round(float(r), 3) for r in np.linspace(0.10, 0.96, 44)} | {0.5, 0.8, 0.95})
    UNIT_CURVE = [
        {
            "rho": r,
            "fifo": r / (1.0 / r - 1.0),
            "sjf": sjf_theory(1.0, 1.0 / r),
        }
        for r in RHO_GRID
    ]

    def simulate_paired(lam: float, mu: float, n_jobs: int = 2200, warm: int = 300, seed: int = 42) -> dict:
        """Simulate FIFO and non-preemptive SJF on the exact same exponential arrivals and job sizes."""
        rng = random.Random(seed)
        t = 0.0
        jobs: list[tuple[float, float]] = []
        for _ in range(n_jobs):
            t += rng.expovariate(lam)
            jobs.append((t, rng.expovariate(mu)))

        # FIFO simulation
        free_fifo = 0.0
        fifo_waits = np.empty(n_jobs, dtype=float)
        fifo_dep = np.empty(n_jobs, dtype=float)
        for k, (arr, sz) in enumerate(jobs):
            start = arr if arr >= free_fifo else free_fifo
            fifo_waits[k] = start - arr
            free_fifo = start + sz
            fifo_dep[k] = free_fifo

        # Non-preemptive SJF simulation
        sjf_waits = np.empty(n_jobs, dtype=float)
        heap: list[tuple[float, float, int]] = []
        idx, now = 0, 0.0
        while idx < n_jobs or heap:
            if not heap and idx < n_jobs and jobs[idx][0] > now:
                now = jobs[idx][0]
            while idx < n_jobs and jobs[idx][0] <= now:
                heapq.heappush(heap, (jobs[idx][1], jobs[idx][0], idx))
                idx += 1
            sz, arr, k = heapq.heappop(heap)
            sjf_waits[k] = now - arr
            now += sz

        t0 = jobs[warm][0]
        t_end = fifo_dep[-1]
        arr_arr = np.array([j[0] for j in jobs], dtype=float)
        sz_arr = np.array([j[1] for j in jobs], dtype=float)
        overlap = np.maximum(0.0, np.minimum(fifo_dep, t_end) - np.maximum(arr_arr, t0))
        l_sim = float(np.sum(overlap) / max(t_end - t0, 1e-9))

        wf = fifo_waits[warm:]
        ws = sjf_waits[warm:]
        sz = sz_arr[warm:]
        qs = np.quantile(sz, [0.25, 0.50, 0.75])
        bins = np.digitize(sz, qs)
        quartiles = []
        for q_idx, q_lbl in enumerate(("Q1", "Q2", "Q3", "Q4")):
            mask = bins == q_idx
            quartiles.append({
                "q": q_lbl,
                "fifo": float(np.mean(wf[mask])),
                "sjf": float(np.mean(ws[mask])),
            })

        return {
            "fifo_wq": float(np.mean(wf)),
            "sjf_wq": float(np.mean(ws)),
            "fifo_p90": float(np.quantile(wf, 0.90)),
            "sjf_p90": float(np.quantile(ws, 0.90)),
            "fifo_L": l_sim,
            "quartiles": quartiles,
        }

    def verify_baseline() -> None:
        """Guard that closed forms and SJF integral match Card 18 output.txt across rho = 0.5, 0.8, 0.95."""
        expected = [
            (0.5, 0.500, 1.000, 0.356),
            (0.8, 3.200, 4.000, 1.506),
            (0.95, 18.050, 19.000, 5.001),
        ]
        for rho, wq_f_exp, l_exp, wq_sjf_exp in expected:
            mu = 1.0 / rho
            wq_f = rho / (mu - 1.0)
            l_val = 1.0 * (wq_f + 1.0 / mu)
            wq_s = sjf_theory(1.0, mu)
            assert abs(wq_f - wq_f_exp) < 1e-3
            assert abs(l_val - l_exp) < 1e-3
            assert abs(wq_s - wq_sjf_exp) < 2e-3

        assert abs(sjf_theory(2.0, 2.0 / 0.8) - 0.5 * sjf_theory(1.0, 1.0 / 0.8)) < 1e-9
        sim = simulate_paired(1.0, 1.0 / 0.8)
        assert sim["sjf_wq"] < sim["fifo_wq"]

    verify_baseline()

    COPY = {
        "ko": {
            "title": "# 카드 18. WIP·사이클타임과 디스패칭(M/M/1): 100% 근처 대기시간 폭증",
            "intro": (
                "DAG 안의 **가동률 $\\rho$**와 **도착률 $\\lambda$**를 드래그해 보세요. "
                "가동률이 `0.90`을 넘으면 대기시간이 수직 상승(하키스틱)하며, **SJF**는 평균 대기를 크게 줄이지만 **가장 긴 25%(Q4) 작업**은 FIFO보다 더 기다릴 수 있습니다. *(가상 수치)*"
            ),
            "dag_labels": {
                "mu": "처리율 (jobs/h)",
                "wq_fifo": "FIFO 평균 대기 (h)",
                "w_total": "FIFO 총 사이클타임 (h)",
                "wip": "평균 WIP (Little 법칙)",
                "wq_sjf": "SJF 평균 대기 (h)",
            },
            "param_labels": {"lam": "도착률 λ (jobs/h)", "rho": "가동률 ρ"},
            "notes": {
                "little": "Little의 법칙: $L = \\lambda W$ — 대기줄이 길어지면 재공(WIP)도 비례해 불어납니다",
                "sjf": "짧은 작업 우선(SJF)은 평균 대기를 줄이지만 긴 작업의 꼬리 대기를 키울 수 있습니다",
            },
            "hockey_title": "하키스틱 곡선: 가동률 ρ vs 평균 대기시간 $W_q$",
            "quart_title": "동일 작업 2,200건 시뮬레이션: 작업 크기 분위별 평균 대기",
            "ax_rho": "가동률 ρ",
            "ax_wq": "평균 대기시간 W_q (h)",
            "ax_q": "작업 크기 분위 (Q1=최단 25% … Q4=최장 25%)",
            "readout": (
                "### 현재 상태 (`λ = {lam:.1f}` jobs/h, `ρ = {rho:.2f}`, `μ = {mu:.2f}` jobs/h)\n"
                "- **이론식(FIFO):** 평균 대기 $W_q = {wq_f:.3f}$ h · 총 체류 $W = {w_f:.3f}$ h · **평균 WIP $L = {L:.3f}$** ($= \\lambda W$)\n"
                "- **이론식(SJF):** 평균 대기 $W_q^{{\\text{{SJF}}}} = {wq_s:.3f}$ h (FIFO 대비 **{cut:.1f}%** 단축)\n"
                "- **짝지은 시뮬레이션(`2,200`건, seed `42`):** FIFO `{sim_f:.3f}` h (`p90={p90_f:.2f}`) vs SJF `{sim_s:.3f}` h (`p90={p90_s:.2f}`), 실측 WIP `{sim_L:.2f}`\n"
                "- **주의(긴 작업 지연):** 최장 25%(Q4) 평균 대기 — FIFO `{q4_f:.2f}` h vs SJF **`{q4_s:.2f}` h**"
            ),
            "footer": "출처: `or-cards` [examples/18-wip-dispatching](https://github.com/ie-on-ai/or-cards/tree/main/examples/18-wip-dispatching) (`model.py`, `VERIFY.md`) · 합성 데이터 · 브라우저(WASM) 실행.",
        },
        "en": {
            "title": "# Card 18. WIP, Cycle Time & Dispatching (M/M/1): Why Utilization Near 100% Explodes",
            "intro": (
                "Drag **utilization $\\rho$** or **arrival rate $\\lambda$** inside the FormulaDAG. "
                "Near `ρ = 0.9+`, mean wait shoots up like a hockey stick; **SJF** slashes average wait, yet the **longest 25% of jobs (Q4)** can wait longer than under FIFO. *(Synthetic numbers)*"
            ),
            "dag_labels": {
                "mu": "Service rate (jobs/h)",
                "wq_fifo": "FIFO mean wait (h)",
                "w_total": "FIFO cycle time (h)",
                "wip": "Mean WIP (Little's law)",
                "wq_sjf": "SJF mean wait (h)",
            },
            "param_labels": {"lam": "Arrival rate λ (jobs/h)", "rho": "Utilization ρ"},
            "notes": {
                "little": "Little's law: $L = \\lambda W$ — longer wait directly inflates WIP",
                "sjf": "Shortest-job-first cuts mean wait, at the cost of tail delay for long jobs",
            },
            "hockey_title": "Hockey-Stick Curve: Utilization ρ vs Mean Queue Wait $W_q$",
            "quart_title": "Paired Simulation (2,200 jobs): Mean Wait by Job-Size Quartile",
            "ax_rho": "Utilization ρ",
            "ax_wq": "Mean queue wait W_q (h)",
            "ax_q": "Job-size quartile (Q1=shortest 25% … Q4=longest 25%)",
            "readout": (
                "### Live Readout (`λ = {lam:.1f}` jobs/h, `ρ = {rho:.2f}`, `μ = {mu:.2f}` jobs/h)\n"
                "- **Closed form (FIFO):** mean wait $W_q = {wq_f:.3f}$ h · cycle time $W = {w_f:.3f}$ h · **mean WIP $L = {L:.3f}$** ($= \\lambda W$)\n"
                "- **Phipps/Schrage (SJF):** mean wait $W_q^{{\\text{{SJF}}}} = {wq_s:.3f}$ h (**{cut:.1f}%** shorter than FIFO)\n"
                "- **Paired DES (`2,200` jobs, seed `42`):** FIFO `{sim_f:.3f}` h (`p90={p90_f:.2f}`) vs SJF `{sim_s:.3f}` h (`p90={p90_s:.2f}`), empirical WIP `{sim_L:.2f}`\n"
                "- **Fairness trade-off:** Longest 25% (Q4) mean wait — FIFO `{q4_f:.2f}` h vs SJF **`{q4_s:.2f}` h**"
            ),
            "footer": "Source: `or-cards` [examples/18-wip-dispatching](https://github.com/ie-on-ai/or-cards/tree/main/examples/18-wip-dispatching) (`model.py`, `VERIFY.md`) · synthetic data · runs in-browser (WASM).",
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
    dag = mo.ui.anywidget(
        FormulaDAG(
            {
                "mu": {
                    "tex": r"\mu = \frac{\tangle{lam}}{\tangle{rho}}",
                    "label": _t["dag_labels"]["mu"],
                    "digits": 2,
                    "color": HANJI["blue"],
                    "fn": lambda lam, rho: lam / rho,
                },
                "wq_fifo": {
                    "tex": r"W_q^{\text{FIFO}} = \frac{\tangle{rho}}{\use{mu} - \tangle{lam}}",
                    "label": _t["dag_labels"]["wq_fifo"],
                    "digits": 3,
                    "color": HANJI["amber"],
                    "fn": lambda rho, mu, lam: rho / (mu - lam),
                },
                "w_total": {
                    "tex": r"W = \use{wq_fifo} + \frac{1}{\use{mu}}",
                    "label": _t["dag_labels"]["w_total"],
                    "digits": 3,
                    "color": HANJI["amber"],
                    "fn": lambda wq_fifo, mu: wq_fifo + 1.0 / mu,
                },
                "wip": {
                    "tex": r"L = \note{little}{\tangle{lam} \cdot \use{w_total}}",
                    "label": _t["dag_labels"]["wip"],
                    "digits": 3,
                    "row": 3,
                    "color": HANJI["blue"],
                    "fn": lambda lam, w_total: lam * w_total,
                },
                "wq_sjf": {
                    "tex": r"W_q^{\text{SJF}} = \note{sjf}{\int_0^\infty \frac{\tangle{lam}\,e^{-\use{mu}x}}{\use{mu}\,(1-\rho(x))^2}\,dx}",
                    "label": _t["dag_labels"]["wq_sjf"],
                    "digits": 3,
                    "row": 3,
                    "color": HANJI["pine"],
                    "fn": lambda lam, mu: sjf_theory(lam, mu),
                },
            },
            parameters={
                "lam": {
                    "value": 1.0, "min_value": 0.5, "max_value": 3.0, "step": 0.1,
                    "digits": 1, "display": "symbol", "symbol": r"\lambda",
                    "label": _t["param_labels"]["lam"], "color": HANJI["blue"],
                },
                "rho": {
                    "value": 0.80, "min_value": 0.10, "max_value": 0.96, "step": 0.01,
                    "digits": 2, "display": "number", "symbol": r"\rho",
                    "label": _t["param_labels"]["rho"], "color": HANJI["amber"],
                },
            },
            notes={
                "little": {"text": _t["notes"]["little"], "side": "bottom", "color": HANJI["blue"]},
                "sjf": {"text": _t["notes"]["sjf"], "side": "bottom", "color": HANJI["pine"]},
            },
            theme=_theme,
        )
    )
    dag
    return (dag,)


@app.cell(hide_code=True)
def _(dag, lang):
    _t = COPY[lang.value]
    _v = dag.values
    _c = dag.committed_values
    _outs = dag.outputs
    _couts = dag.committed_outputs

    _lam = float(_v.get("lam", 1.0))
    _rho = float(_v.get("rho", 0.80))
    _mu = float(_outs.get("mu") or (_lam / _rho))
    _wq_f = float(_outs.get("wq_fifo") or (_rho / (_mu - _lam)))
    _w_f = float(_outs.get("w_total") or (_wq_f + 1.0 / _mu))
    _wip = float(_outs.get("wip") or (_lam * _w_f))
    _wq_s = float(_outs.get("wq_sjf") or sjf_theory(_lam, _mu))

    _changed = abs(_v["lam"] - _c["lam"]) > 1e-9 or abs(_v["rho"] - _c["rho"]) > 1e-9
    _curve_rows = []
    for _pt in UNIT_CURVE:
        _curve_rows.append({"rho": _pt["rho"], "wq": _pt["fifo"] / _lam, "rule": "FIFO", "ck": "amber"})
        _curve_rows.append({"rho": _pt["rho"], "wq": _pt["sjf"] / _lam, "rule": "SJF", "ck": "pine"})

    _cur_pts = [
        {"rho": _rho, "wq": _wq_f, "ck": "amber"},
        {"rho": _rho, "wq": _wq_s, "ck": "pine"},
    ]
    _ghost_pts = (
        [
            {"rho": float(_c["rho"]), "wq": float(_couts["wq_fifo"])},
            {"rho": float(_c["rho"]), "wq": float(_couts["wq_sjf"])},
        ]
        if _changed and _couts.get("wq_fifo") is not None
        else []
    )

    _y_max = max(25.0 / _lam, _wq_f * 1.15)
    _is_dark = mo.app_meta().theme == "dark"

    _hockey_plot = ObservablePlot(
        """
        const rootCls = document.documentElement.classList;
        const bodyCls = document.body.classList;
        const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
        const pick = (k) => palette[k][dark ? "dark" : "light"];
        return Plot.plot({
            width,
            height,
            marginLeft: 50,
            marginBottom: 42,
            marginTop: 22,
            marginRight: 20,
            x: { domain: [0.10, 0.96], grid: true, label: axRho },
            y: { domain: [0, yMax], grid: true, label: axWq },
            marks: [
                Plot.ruleX([rhoCur], { stroke: pick("muted"), strokeDasharray: "4,3", strokeWidth: 1.5 }),
                Plot.line(curveRows.filter(d => d.rule === "FIFO"), { x: "rho", y: "wq", stroke: pick("amber"), strokeWidth: 2.5, clip: true }),
                Plot.line(curveRows.filter(d => d.rule === "SJF"), { x: "rho", y: "wq", stroke: pick("pine"), strokeWidth: 2.5, clip: true }),
                Plot.dot(ghostPts, { x: "rho", y: "wq", r: 5.5, stroke: pick("muted"), fill: "none", strokeWidth: 1.8 }),
                Plot.dot(curPts, { x: "rho", y: "wq", r: 6.5, fill: (d) => pick(d.ck), stroke: "white", strokeWidth: 1.5 }),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": _is_dark,
            "axRho": _t["ax_rho"],
            "axWq": _t["ax_wq"],
            "rhoCur": _rho,
            "yMax": float(_y_max),
            "curveRows": _curve_rows,
            "curPts": _cur_pts,
            "ghostPts": _ghost_pts,
        },
        width=460,
        height=320,
    )

    _sim = simulate_paired(_lam, _mu)
    _q_bars = []
    for _row in _sim["quartiles"]:
        _q_bars.append({"q": _row["q"], "rule": "FIFO", "wait": round(_row["fifo"], 3), "ck": "amber"})
        _q_bars.append({"q": _row["q"], "rule": "SJF", "wait": round(_row["sjf"], 3), "ck": "pine"})

    _quart_plot = ObservablePlot(
        """
        const rootCls = document.documentElement.classList;
        const bodyCls = document.body.classList;
        const dark = bodyCls.contains("dark") || rootCls.contains("dark") || (!bodyCls.contains("light") && !rootCls.contains("light") && isDark);
        const pick = (k) => palette[k][dark ? "dark" : "light"];
        return Plot.plot({
            width,
            height,
            marginLeft: 48,
            marginBottom: 42,
            marginTop: 22,
            marginRight: 16,
            fx: { label: axQ },
            x: { axis: null },
            y: { grid: true, label: axWq },
            marks: [
                Plot.barY(qBars, { fx: "q", x: "rule", y: "wait", fill: (d) => pick(d.ck), rx: 2 }),
                Plot.ruleY([0]),
            ],
        })
        """,
        variables={
            "palette": HANJI,
            "isDark": _is_dark,
            "axQ": _t["ax_q"],
            "axWq": _t["ax_wq"],
            "qBars": _q_bars,
        },
        width=440,
        height=320,
    )

    _cut_pct = 100.0 * (1.0 - _wq_s / _wq_f) if _wq_f > 0 else 0.0
    _q4 = _sim["quartiles"][-1]
    _readout_md = _t["readout"].format(
        lam=_lam,
        rho=_rho,
        mu=_mu,
        wq_f=_wq_f,
        w_f=_w_f,
        L=_wip,
        wq_s=_wq_s,
        cut=_cut_pct,
        sim_f=_sim["fifo_wq"],
        sim_s=_sim["sjf_wq"],
        p90_f=_sim["fifo_p90"],
        p90_s=_sim["sjf_p90"],
        sim_L=_sim["fifo_L"],
        q4_f=_q4["fifo"],
        q4_s=_q4["sjf"],
    )

    _charts = mo.hstack(
        [
            mo.vstack([mo.md(f"**{_t['hockey_title']}**"), _hockey_plot], gap=0.25),
            mo.vstack([mo.md(f"**{_t['quart_title']}**"), _quart_plot], gap=0.25),
        ],
        align="start",
        gap=1.2,
    )
    mo.vstack([_charts, mo.md(_readout_md)], gap=0.75)
    return


@app.cell(hide_code=True)
def _(lang):
    mo.md(f"<small>{COPY[lang.value]['footer']}</small>")
    return


if __name__ == "__main__":
    app.run()
