"""Card 1 on a plane: the shape of plans that fit the hours, two equal-profit lines, the corners and the simplex walk.
Every number comes from plane.py (corners(), dantzig_walk(), the HiGHS plan), which run.sh checks; nothing is typed in.
Upright 1080 x 1440 for phones (Naver) and for Blogger's 520 px column. Invented numbers (card 1 without product C).
Run: unset VIRTUAL_ENV; uv run --python 3.12 --with-requirements ../requirements.txt --with matplotlib==3.10.7 python make_plane.py"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyArrowPatch, Polygon
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import plane  # noqa: E402

FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
font_manager.fontManager.addfont(FONT)
plt.rcParams["font.family"] = font_manager.FontProperties(fname=FONT).get_name()
PAPER, INK, INK2, GRID, NAVY, ORANGE, FILL = "#F3EDDF", "#1B1916", "#3A3733", "#D6D2C6", "#23438E", "#C25609", "#DCE3F0"

corners = plane.corners(plane.cap)
walk = plane.dantzig_walk(plane.cap)
x_best, best, _ = plane.highs(plane.cap, "highs-ds")
values = [float(plane.profit @ p) for p in corners]
assert np.allclose(walk[-1], x_best) and np.isclose(max(values), best)
low = sorted(set(round(v) for v in values))[-2]          # the profit shared by two corners (1200)

T = {
 "ko": dict(title="이익이 가장 큰 계획은 꼭짓점에 있습니다",
            sub="가로축은 제품 A, 세로축은 제품 B의 수량입니다.\n색칠한 영역이 세 설비군의 가용 시간을 지키는 계획(실행 가능 영역)입니다.",
            xa="제품 A 수량(개)", ya="제품 B 수량(개)", groups=["설비군 1 (여유 {} h)", "설비군 2", "설비군 3"],
            line="이익 {:,}", best="이익이 가장 큰 계획\nA {}, B {} · 이익 {:,}",
            walk="단체법(simplex)의 이동: 이익을 키우는 모서리를 따라 꼭짓점에서 꼭짓점으로", step="이동 {}",
            note="이익 {:,}의 등이익선은 영역과 꼭짓점 ({}, {}) 한 점에서만 만납니다.",
            src="출처: OR 카드 1 예제에서 제품 C를 뺀 것(가상 수치), 계산 HiGHS 1.16.0·모든 꼭짓점 비교"),
 "en": dict(title="The most profitable plan sits at a corner",
            sub="Units of product A across, product B up.\nThe shaded region keeps the hours of all three machine groups (the feasible region).",
            xa="Units of product A", ya="Units of product B", groups=["Group 1 ({} h spare)", "Group 2", "Group 3"],
            line="profit {:,}", best="Most profitable plan\nA {}, B {} · profit {:,}",
            walk="Simplex moves: along an edge that raises profit, corner to corner", step="move {}",
            note="The equal-profit line for {:,} meets the region only at the corner ({}, {}).",
            src="Source: OR card 1 example without product C (invented numbers); solved by HiGHS 1.16.0, all corners compared"),
}


def fit(fig):
    """Shrink a heading that runs past the right margin (English headings are longer)."""
    fig.canvas.draw(); r = fig.canvas.get_renderer(); w = fig.bbox.width
    for tx in fig.texts:
        while tx.get_window_extent(r).x1 > 0.95 * w and tx.get_fontsize() > 14:
            tx.set_fontsize(tx.get_fontsize() - 1)


def beside(ax, x, slope, intercept, text, off, **kw):
    """Write `text` along the line y = intercept + slope*x at x, moved `off` points off the line (positive: above)."""
    p0, p1 = ax.transData.transform((0, 0)), ax.transData.transform((1, slope))
    ang = np.degrees(np.arctan2(p1[1] - p0[1], p1[0] - p0[0]))
    nx, ny = -np.sin(np.radians(ang)), np.cos(np.radians(ang))
    ax.annotate(text, (x, intercept + slope * x), xytext=(off * nx, off * ny), textcoords="offset points",
                rotation=ang, rotation_mode="anchor", ha="center", va="center", **kw)


def draw(lang, name):
    t = T[lang]
    fig = plt.figure(figsize=(10.8, 14.4), dpi=100, facecolor=PAPER)
    ax = fig.add_axes([0.14, 0.2, 0.8, 0.56], facecolor=PAPER)
    X, Y = 46, 58
    ax.set_xlim(0, X); ax.set_ylim(0, Y)
    ax.add_patch(Polygon(corners, closed=True, facecolor=FILL, edgecolor="none", zorder=1))
    a = np.linspace(0, X, 200)
    spare = round(plane.cap[0] - plane.hours[0] @ x_best)
    for i, (h, c) in enumerate(zip(plane.hours, plane.cap)):
        b = (c - h[0] * a) / h[1]
        ax.plot(a, b, color=INK2 if i == 0 else NAVY, lw=2.2, ls=(0, (2, 2)) if i == 0 else "-", zorder=2)
    # each label beside its own line (slope and intercept from the model), never on it
    line = lambda i: (-plane.hours[i][0] / plane.hours[i][1], plane.cap[i] / plane.hours[i][1])
    beside(ax, 35.0, *line(0), t["groups"][0].format(spare), 20, fontsize=20, color=INK2)
    beside(ax, 29.5, *line(1), t["groups"][1], 18, fontsize=20, color=NAVY)
    beside(ax, 12.8, *line(2), t["groups"][2], 20, fontsize=20, color=NAVY)
    slope = -plane.profit[0] / plane.profit[1]
    for v in (low, round(best)):
        b = (v - plane.profit[0] * a) / plane.profit[1]
        ax.plot(a, b, color=ORANGE, lw=1.8, ls=(0, (6, 4)), alpha=0.9, zorder=2)
    beside(ax, 9.0, slope, low / plane.profit[1], t["line"].format(low), -18, fontsize=19, color=ORANGE)
    beside(ax, 37.5, slope, round(best) / plane.profit[1], t["line"].format(round(best)), 18, fontsize=19,
           color=ORANGE, fontweight="bold")
    for p, v in zip(corners, values):
        ax.plot(*p, "o", ms=11, color=INK if not np.isclose(v, best) else ORANGE, zorder=5)
    for p, v in zip(corners, values):
        if np.isclose(v, best):
            continue
        dx, dy = (1.0, 1.2) if p[1] > 0 else (0.8, 1.2)
        if p[0] == 0 and p[1] == 0:
            dx, dy = 0.8, 0.9
        ax.text(p[0] + dx, p[1] + dy, f"({p[0]:.0f}, {p[1]:.0f})  {v:,.0f}", fontsize=19, color=INK, zorder=6)
    ax.annotate(t["best"].format(int(round(x_best[0])), int(round(x_best[1])), int(round(best))), xy=x_best,
                xytext=(28.6, 49.0), fontsize=23, color=ORANGE, fontweight="bold",
                arrowprops=dict(arrowstyle="-|>", color=ORANGE, lw=2.2), zorder=6)
    for k, (p, q) in enumerate(zip(walk, walk[1:]), 1):
        ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>,head_width=7,head_length=12", color=ORANGE, lw=3.4,
                                     shrinkA=9, shrinkB=11, zorder=4))
        m = (p + q) / 2
        ax.text(m[0] + (0 if k == 1 else 0.9), m[1] + (1.4 if k == 1 else -3.0), t["step"].format(k), fontsize=20,
                color=ORANGE, fontweight="bold")
    ax.set_xlabel(t["xa"], fontsize=22, color=INK2, labelpad=10)
    ax.set_ylabel(t["ya"], fontsize=22, color=INK2, labelpad=10)
    ax.tick_params(labelsize=18, colors=INK2, length=0)
    ax.set_xticks(range(0, X + 1, 10)); ax.set_yticks(range(0, Y + 1, 10))
    ax.grid(color=GRID, lw=1.0, zorder=0)
    for s in ax.spines.values():
        s.set_visible(False)
    fig.text(0.06, 0.955, t["title"], fontsize=40, color=INK, fontweight="bold", va="top")
    fig.text(0.06, 0.895, t["sub"], fontsize=22, color=INK2, va="top", linespacing=1.5)
    fig.text(0.06, 0.125, t["walk"], fontsize=21, color=ORANGE, va="top", fontweight="bold")
    fig.text(0.06, 0.09, t["note"].format(int(round(best)), int(round(x_best[0])), int(round(x_best[1]))), fontsize=21,
             color=INK, va="top")
    fig.text(0.06, 0.03, t["src"], fontsize=16, color=INK2, va="bottom")
    fit(fig)
    fig.savefig(HERE / name, dpi=100, facecolor=PAPER)


draw("ko", "plane-ko.png")
draw("en", "plane-en.png")
print("written:", "plane-ko.png", "plane-en.png")
