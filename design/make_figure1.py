#!/usr/bin/env python
"""Figure 1 - agent workflow of the team-size/disruption reproduction pipeline.

Run from the repo root:
    .venv/bin/python design/make_figure1.py

Writes design/figure1.pdf (vector, fonts embedded) and design/figure1.png (300 dpi).
All coordinates are in millimetres: the axes span the whole 7.2 x 3.6 in canvas,
so one data unit is exactly 1 mm on the page.  A small layout lint runs after
drawing and reports text that overlaps, leaves its box, or is crossed by an arrow.
"""
from pathlib import Path
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch, PathPatch, Polygon
from matplotlib.path import Path as MPath

OUT_DIR = Path(__file__).resolve().parent

# ----------------------------------------------------------------------------- style
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "pdf.fonttype": 42,          # embed TrueType, keep text as text
    "ps.fonttype": 42,
    "svg.fonttype": "none",
})

FIG_W_IN, FIG_H_IN = 7.2, 3.6
W, H = FIG_W_IN * 25.4, FIG_H_IN * 25.4          # 182.88 x 91.44 mm
ML, MR = 3.5, W - 3.5                            # left / right content limits

# palette: 4 low-saturation hues + dark grey text
AGENT_F, AGENT_E = "#DDE7F1", "#5E7FA3"          # agents (blue-grey)
ART_F, ART_E = "#F2EBD9", "#A8935E"              # artifacts / data (sand)
GREY_F, GREY_E = "#EFEFEF", "#8C8C8C"            # external service + harness
ACC_F, ACC_E = "#F3DFD8", "#B4634D"              # check / control loops (terracotta)
TXT, TXT2, FLOW = "#333333", "#555555", "#555555"

FS = 7.0          # body text (6.9 pt when printed at 180 mm)
FS_NAME = 8.5     # agent names
FS_HEAD = 7.8     # other box headings
LW_BOX = 0.8
HEAD_L, HEAD_W = 1.9, 0.8   # arrow head length / half-width (mm)

# vertical bands (mm)
CAP_Y = (6.4, 3.2)           # caption line centres
HAR = (10.5, 16.5)           # harness band
T3_TOP = 39.5                # artifact row: boxes hang from this line
T2 = (45.5, 63.0)            # agent row
T1 = (73.0, 88.8)            # input / external service / legend row
T2_MID = (T2[0] + T2[1]) / 2

fig = plt.figure(figsize=(FIG_W_IN, FIG_H_IN), facecolor="white")
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")
renderer = fig.canvas.get_renderer()

BOXES = {}     # name -> (x0, y0, x1, y1)
TEXTS = []     # (artist, owner box name or None)
SEGS = []      # (name, [(x, y), ...])


# --------------------------------------------------------------------------- helpers
def rbox(name, x0, y0, x1, y1, fc, ec, lw=LW_BOX, ls="-", r=1.3, z=2):
    ax.add_patch(FancyBboxPatch(
        (x0, y0), x1 - x0, y1 - y0,
        boxstyle=f"round,pad=0,rounding_size={r}",
        fc=fc, ec=ec, lw=lw, ls=ls, zorder=z, joinstyle="round"))
    if name:
        BOXES[name] = (x0, y0, x1, y1)


def label(x, y, s, owner=None, size=FS, weight="normal", color=TXT,
          ha="center", va="center", style="normal", z=5):
    t = ax.text(x, y, s, fontsize=size, fontweight=weight, color=color,
                ha=ha, va=va, fontstyle=style, zorder=z)
    TEXTS.append((t, owner))
    return t


def measure(s, size=FS, weight="normal", style="normal"):
    t = ax.text(0, 0, s, fontsize=size, fontweight=weight, fontstyle=style)
    w = t.get_window_extent(renderer).width * 25.4 / fig.dpi
    t.remove()
    return w


def rich_line(x, y, parts, owner=None, ha="left", size=FS, color=TXT):
    """One line made of (text, weight) parts, laid out by measured widths."""
    space = measure("a b", size) - measure("ab", size)
    widths = [measure(s, size, w) for s, w in parts]
    total = sum(widths) + space * (len(parts) - 1)
    cx = x - total / 2 if ha == "center" else x
    for (s, w), wd in zip(parts, widths):
        label(cx, y, s, owner, size=size, weight=w, color=color, ha="left")
        cx += wd + space


def _rounded(pts, r):
    pts = [np.asarray(p, float) for p in pts]
    verts, codes = [pts[0]], [MPath.MOVETO]
    for a, p, b in zip(pts[:-2], pts[1:-1], pts[2:]):
        la, lb = np.linalg.norm(p - a), np.linalg.norm(b - p)
        rr = min(r, la / 2, lb / 2)
        verts += [p - (p - a) / la * rr, p, p + (b - p) / lb * rr]
        codes += [MPath.LINETO, MPath.CURVE3, MPath.CURVE3]
    verts.append(pts[-1])
    codes.append(MPath.LINETO)
    return MPath(verts, codes)


def arrow(name, pts, color=FLOW, lw=0.9, ls="-", head=True, r=1.2, z=4):
    """Poly-line arrow with softly rounded elbows and a flat triangular head."""
    pts = [np.asarray(p, float) for p in pts]
    SEGS.append((name, [tuple(p) for p in pts]))
    body = list(pts)
    if head:
        d = pts[-1] - pts[-2]
        d /= np.linalg.norm(d)
        n = np.array([-d[1], d[0]])
        tip, base = pts[-1], pts[-1] - d * HEAD_L
        body[-1] = pts[-1] - d * HEAD_L * 0.9
        ax.add_patch(Polygon([tip, base + n * HEAD_W, base - n * HEAD_W],
                             closed=True, fc=color, ec="none", zorder=z + 0.1))
    path = _rounded(body, r) if r > 0 else MPath(body)
    ax.add_patch(PathPatch(path, fc="none", ec=color, lw=lw, ls=ls, zorder=z,
                           capstyle="butt", joinstyle="round"))


def agent(name, x0, x1, title, lines=()):
    rbox(name, x0, T2[0], x1, T2[1], AGENT_F, AGENT_E)
    cx = (x0 + x1) / 2
    label(cx, T2[1] - 3.3, title, name, size=FS_NAME, weight="bold")
    for i, s in enumerate(lines):
        label(cx, T2[1] - 7.35 - 3.15 * i, s, name)
    # prompt tag: small white chip at the bottom of the box
    tag = f"prompts/{title.lower()}.md"
    tw = measure(tag) + 2.4
    ax.add_patch(FancyBboxPatch((cx - tw / 2, T2[0] + 1.2), tw, 3.5,
                                boxstyle="round,pad=0,rounding_size=0.9",
                                fc="white", ec=AGENT_E, lw=0.5, zorder=3))
    label(cx, T2[0] + 2.95, tag, name, color=TXT2)
    return cx


def artifact(name, x0, x1, lines, top=T3_TOP, pitch=3.2, files=1):
    """Artifact box hanging from `top`; the first `files` lines are file names."""
    y0 = top - (len(lines) * pitch + 2.6)
    rbox(name, x0, y0, x1, top, ART_F, ART_E)
    cx = (x0 + x1) / 2
    for i, s in enumerate(lines):
        label(cx, top - 2.9 - pitch * i, s, name, color=TXT if i < files else TXT2)
    return y0


# ----------------------------------------------------------------------- tier 2: agents
PL = (3.5, 32.5)
CO = (43.0, 73.5)
AN = (84.5, 136.5)
WR = (149.0, MR)

pl_cx = agent("planner", *PL, "Planner",
              ["reads paper + task", "hypotheses \u00b7 checks"])
co_cx = agent("collector", *CO, "Collector",
              ["retry \u22642 \u00b7 backoff \u00b7", "credit budget"])
an_cx = agent("analyst", *AN, "Analyst",
              ["disruption  D = (NF \u2212 NB) / (NF + NB + NR)",
               "team-size bins \u00b7 bootstrap 95% CI"])
wr_cx = agent("writer", *WR, "Writer",
              ["templated report \u00b7", "numbers from metrics"])

# self-loop on the Collector (retry policy), drawn on its left edge next to the label
lx, ly, lr = CO[0] - 2.0, T2[1] - 8.9, 2.2
loop = ([(CO[0], ly + lr)]
        + [(lx + lr * np.cos(a), ly + lr * np.sin(a))
           for a in np.radians(np.linspace(90, 270, 40))]
        + [(CO[0], ly - lr)])
arrow("retry-loop", loop, color=ACC_E, lw=0.9, r=0)

# ------------------------------------------------- tier 1: input, external service, legend
IN = PL
rbox("input", IN[0], T1[0], IN[1], T1[1], ART_F, ART_E)
in_cx = (IN[0] + IN[1]) / 2
label(in_cx, T1[1] - 3.0, "Paper + question", "input", size=FS_HEAD)
label(in_cx, T1[1] - 6.5, "Nature 566, 2019", "input", color=TXT2)
label(in_cx, T1[1] - 9.9, "“How does team size", "input", style="italic")
label(in_cx, T1[1] - 13.0, "influence disruption?”", "input", style="italic")

OA = (45.75, 70.75)                       # centred on the Collector
OA_Y = (75.2, 86.6)
rbox("openalex", OA[0], OA_Y[0], OA[1], OA_Y[1], GREY_F, GREY_E, ls=(0, (3.2, 2.0)))
oa_cx = (OA[0] + OA[1]) / 2
label(oa_cx, OA_Y[1] - 3.8, "OpenAlex API", "openalex", size=FS_HEAD)
label(oa_cx, OA_Y[0] + 3.5, "api.openalex.org", "openalex", color=TXT2)

# direction check (decision shape: hexagon with pointed ends), above Analyst -> Writer
CK = (117.0, 149.5)
ck_ind = 4.0
ck_mid = (OA_Y[0] + OA_Y[1]) / 2
ax.add_patch(Polygon(
    [(CK[0], ck_mid), (CK[0] + ck_ind, OA_Y[1]), (CK[1] - ck_ind, OA_Y[1]),
     (CK[1], ck_mid), (CK[1] - ck_ind, OA_Y[0]), (CK[0] + ck_ind, OA_Y[0])],
    closed=True, fc=ACC_F, ec=ACC_E, lw=LW_BOX, zorder=2, joinstyle="round"))
BOXES["check"] = (CK[0], OA_Y[0], CK[1], OA_Y[1])
ck_cx = (CK[0] + CK[1]) / 2
label(ck_cx, OA_Y[1] - 3.8, "direction check", "check", size=FS_HEAD)
label(ck_cx, OA_Y[0] + 3.5, "vs. paper (H1\u2026Hn)", "check")

# legend (top-right corner)
LG_SW = 5.0
LG_X = MR - (LG_SW + 1.6 + measure("external service")) - 0.3
lg_rows = [ck_mid + 3.75 * k for k in (1.5, 0.5, -0.5, -1.5)]
rbox("lg-agent", LG_X, lg_rows[0] - 1.25, LG_X + LG_SW, lg_rows[0] + 1.25,
     AGENT_F, AGENT_E, lw=0.7, r=0.7)
rbox("lg-art", LG_X, lg_rows[1] - 1.25, LG_X + LG_SW, lg_rows[1] + 1.25,
     ART_F, ART_E, lw=0.7, r=0.7)
rbox("lg-ext", LG_X, lg_rows[2] - 1.25, LG_X + LG_SW, lg_rows[2] + 1.25,
     GREY_F, GREY_E, lw=0.7, r=0.7, ls=(0, (2.4, 1.6)))
arrow("lg-loop", [(LG_X, lg_rows[3]), (LG_X + LG_SW, lg_rows[3])], color=ACC_E, r=0)
for y, s in zip(lg_rows, ["LLM agent", "artifact / data", "external service",
                          "control loop"]):
    label(LG_X + LG_SW + 1.6, y, s, ha="left")

# -------------------------------------------------------------- tier 3: artifacts on disk
PLAN = (24.0, 51.5)
artifact("plan", *PLAN, ["results/plan.md", "hypotheses H1\u2026Hn",
                         "metric definitions", "figure list"])

# data store: flat cylinder
ST = (62.5, 98.0)
st_cx, st_rx, st_ry = (ST[0] + ST[1]) / 2, (ST[1] - ST[0]) / 2, 1.5
st_top_c = T3_TOP - st_ry            # centre line of the top ellipse
st_lines = ["data/raw cache", "focal_papers / citers /",
            "ref_citer_counts .parquet", "manifest.json"]
st_bot_c = st_top_c - (len(st_lines) * 3.2 + 3.3)
th = np.linspace(0, np.pi, 50)
top_arc = [(st_cx + st_rx * np.cos(t), st_top_c + st_ry * np.sin(t)) for t in th]
bot_arc = [(st_cx - st_rx * np.cos(t), st_bot_c - st_ry * np.sin(t)) for t in th]
ax.add_patch(Polygon(top_arc + bot_arc, closed=True, fc=ART_F, ec=ART_E, lw=LW_BOX,
                     zorder=2, joinstyle="round"))
ax.add_line(Line2D([st_cx - st_rx * np.cos(t) for t in th],
                   [st_top_c - st_ry * np.sin(t) for t in th],
                   color=ART_E, lw=LW_BOX, zorder=2.1))
BOXES["store"] = (ST[0], st_bot_c - st_ry, ST[1], st_top_c)
for i, s in enumerate(st_lines):
    label(st_cx, st_top_c - 4.3 - 3.2 * i, s, "store",
          color=TXT if i in (0, 3) else TXT2)


def store_top(x):
    return st_top_c + st_ry * np.sqrt(1 - ((x - st_cx) / st_rx) ** 2)


FIGS = (122.5, 155.0)
artifact("figs", *FIGS, ["figures + metrics.json"], pitch=3.4)
OUT = (161.5, MR)
artifact("outputs", *OUT, ["report.pdf", "README.md"], files=2)

# ------------------------------------------------------------------------ harness band
rbox("harness", ML, HAR[0], MR, HAR[1], GREY_F, GREY_E, lw=0.7, r=1.1)
rich_line(W / 2, (HAR[0] + HAR[1]) / 2,
          [("Harness:", "bold"),
           ("run_pipeline.py — stage gates · ≤2 retries per stage · "
            "every attempt logs inputs/outputs to artifacts/runs/<run>/<role>/", "normal")],
          owner="harness", ha="center")

wr_hx = (FIGS[1] + OUT[0]) / 2            # Writer connector runs between its two artifacts
for nm, x in [("planner", pl_cx), ("collector", co_cx), ("analyst", an_cx),
              ("writer", wr_hx)]:
    ax.add_line(Line2D([x, x], [HAR[1], T2[0]], color=GREY_E, lw=0.6,
                       ls=(0, (1.0, 1.6)), zorder=1.5))
    ax.add_patch(plt.Circle((x, T2[0]), 0.55, fc=GREY_E, ec="none", zorder=3.5))
    ax.add_patch(plt.Circle((x, HAR[1]), 0.55, fc=GREY_E, ec="none", zorder=3.5))
    SEGS.append((f"harness-{nm}", [(x, HAR[1]), (x, T2[0])]))

# ------------------------------------------------------------------------- flow arrows
# input -> Planner
arrow("input>planner", [(pl_cx, T1[0]), (pl_cx, T2[1])])

# agent -> artifact -> next agent (every hand-off goes through a file on disk)
x = (PLAN[0] + PL[1]) / 2
arrow("planner>plan", [(x, T2[0]), (x, T3_TOP)])
x = (CO[0] + PLAN[1]) / 2
arrow("plan>collector", [(x, T3_TOP), (x, T2[0])])
x = (ST[0] + CO[1]) / 2
arrow("collector>store", [(x, T2[0]), (x, store_top(x))])
x = (AN[0] + ST[1]) / 2
arrow("store>analyst", [(x, store_top(x)), (x, T2[0])])
x = (FIGS[0] + AN[1]) / 2
arrow("analyst>figs", [(x, T2[0]), (x, T3_TOP)])
x = (WR[0] + FIGS[1]) / 2
arrow("figs>writer", [(x, T3_TOP), (x, T2[0])])
x = (OUT[0] + OUT[1]) / 2
arrow("writer>outputs", [(x, T2[0]), (x, T3_TOP)])

# Collector <-> OpenAlex
ymid = (T2[1] + OA_Y[0]) / 2
xq, xr = oa_cx - 2.5, oa_cx + 2.5
arrow("collector>openalex", [(xq, T2[1]), (xq, OA_Y[0])])
arrow("openalex>collector", [(xr, OA_Y[0]), (xr, T2[1])])
label(xq - 1.4, ymid, "batched queries", ha="right")
label(xr + 1.4, ymid, "JSON pages", ha="left")

# Analyst <-> direction check, check -> Writer
xm, xv = CK[0] + 6.5, CK[0] + 14.5
arrow("analyst>check", [(xm, T2[1]), (xm, OA_Y[0])])
label(xm - 1.4, ymid, "metrics", ha="right")
arrow("revise", [(xv, OA_Y[0]), (xv, T2[1])], color=ACC_E, lw=1.0)
label(xv + 1.4, ymid, "revise", ha="left")
xp = (AN[1] + WR[0]) / 2
arrow("pass", [(xp, OA_Y[0]), (xp, T2_MID), (WR[0], T2_MID)])
label(xp + 1.4, ymid, "pass", ha="left")

# check -> Collector: thinner dashed loop
x_nmd = (CO[1] + AN[0]) / 2 + 0.5
arrow("need-more-data",
      [(CK[0], ck_mid), (x_nmd, ck_mid), (x_nmd, T2_MID), (CO[1], T2_MID)],
      color=ACC_E, lw=0.6, ls=(0, (4.0, 2.6)))
label((CK[0] + x_nmd) / 2, ck_mid + 1.8, "need more data")

# ----------------------------------------------------------------------------- caption
CAPTION = ("Agent workflow for reproducing the team-size–disruption result. "
           "Four role-specific LLM agents are coordinated by a harness that gates each "
           "stage, retries failures at most twice and writes every intermediate "
           "artifact to disk.")
prefix = "Figure 1 |"
space = measure("a b") - measure("ab")
pw = measure(prefix, weight="bold")
words, line1 = CAPTION.split(), []
while words and measure(" ".join(line1 + [words[0]])) <= (MR - ML) - pw - space:
    line1.append(words.pop(0))
label(ML, CAP_Y[0], prefix, weight="bold", ha="left")
label(ML + pw + space, CAP_Y[0], " ".join(line1), ha="left")
label(ML, CAP_Y[1], " ".join(words), ha="left")


# -------------------------------------------------------------------------------- lint
def lint():
    fig.canvas.draw()
    inv = ax.transData.inverted()
    issues, tb = [], []
    for t, owner in TEXTS:
        (x0, y0), (x1, y1) = inv.transform(t.get_window_extent(renderer).get_points())
        tb.append((t.get_text()[:28], owner, x0, y0, x1, y1, t.get_fontsize()))
    for s, owner, x0, y0, x1, y1, fs in tb:
        if fs * 180.0 / W < 6.5:
            issues.append(f"text below 6.5 pt at 180 mm: {s!r} ({fs} pt)")
        if x0 < 2.0 or y0 < 1.2 or x1 > W - 2.0 or y1 > H - 1.2:
            issues.append(f"text near/over figure edge: {s!r}")
        if owner:
            bx0, by0, bx1, by1 = BOXES[owner]
            if x0 < bx0 + 0.8 or x1 > bx1 - 0.8 or y0 < by0 + 0.3 or y1 > by1 - 0.3:
                issues.append(f"text leaves its box {owner}: {s!r} "
                              f"[{x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f}]")
        else:
            for bn, (bx0, by0, bx1, by1) in BOXES.items():
                if x0 < bx1 and x1 > bx0 and y0 < by1 and y1 > by0:
                    issues.append(f"free label {s!r} overlaps box {bn}")
    for i in range(len(tb)):
        for j in range(i + 1, len(tb)):
            a, b = tb[i], tb[j]
            if a[2] < b[4] and a[4] > b[2] and a[3] < b[5] and a[5] > b[3]:
                issues.append(f"text overlap: {a[0]!r} / {b[0]!r}")
    for name, pts in SEGS:
        for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
            n = max(2, int(np.hypot(xb - xa, yb - ya) / 0.2))
            for f in np.linspace(0, 1, n):
                px, py = xa + (xb - xa) * f, ya + (yb - ya) * f
                for s, owner, x0, y0, x1, y1, _ in tb:
                    if x0 - 0.5 < px < x1 + 0.5 and y0 - 0.3 < py < y1 + 0.3:
                        issues.append(f"arrow {name} crosses text {s!r}")
                for bn, (bx0, by0, bx1, by1) in BOXES.items():
                    if bx0 + 0.2 < px < bx1 - 0.2 and by0 + 0.2 < py < by1 - 0.2:
                        issues.append(f"arrow {name} runs through box {bn}")
    names = list(BOXES)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = BOXES[names[i]], BOXES[names[j]]
            if a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]:
                issues.append(f"boxes overlap: {names[i]} / {names[j]}")
    for bn, (bx0, by0, bx1, by1) in BOXES.items():
        if bx0 < 2.0 or by0 < 2.0 or bx1 > W - 2.0 or by1 > H - 2.0:
            issues.append(f"box near/over figure edge: {bn}")
    return sorted(set(issues))


problems = lint()
fig.savefig(OUT_DIR / "figure1.pdf", facecolor="white")
fig.savefig(OUT_DIR / "figure1.png", dpi=300, facecolor="white")
print(f"wrote {OUT_DIR / 'figure1.pdf'} and figure1.png "
      f"({FIG_W_IN} x {FIG_H_IN} in, {W:.1f} x {H:.1f} mm)")
if problems:
    print(f"layout lint: {len(problems)} issue(s)")
    for p in problems:
        print("  -", p)
    sys.exit(1 if "--strict" in sys.argv else 0)
print("layout lint: clean")
