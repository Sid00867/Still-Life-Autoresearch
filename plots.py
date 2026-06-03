"""
generate_figures.py
Run from the project root (where results.tsv lives).
Produces four publication-ready figures in figures/ directory:
  1. fig1_density_progression.pdf  — density over runs, one line per n
  2. fig2_solve_time_table.pdf      — final result table with solve times
  3. fig3_mask_scatter.pdf          — per-query solve time vs mask type scatter
  4. fig4_mask_diagram.pdf          — schematic of all mask families
"""

import os, re, csv, math
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec
from matplotlib.patches import FancyBboxPatch, Rectangle
import numpy as np

os.makedirs("figures", exist_ok=True)

# ── shared style ────────────────────────────────────────────────────────────
DARK  = "#ffffff"  # White figure background
PANEL = "#f8f9fa"  # Very light gray/white for the axes panels
ACC   = ["#0288d1","#388e3c","#f57c00","#d81b60","#8e24aa","#00897b"] # Darkened accents
GRID_C = "#e0e0e0" # Light gray grid lines
TEXT   = "#212121" # Dark text
SUBTEXT = "#757575" # Medium gray subtext

plt.rcParams.update({
    "figure.facecolor": DARK, "axes.facecolor": PANEL,
    "axes.edgecolor": GRID_C, "axes.labelcolor": TEXT,
    "xtick.color": SUBTEXT, "ytick.color": SUBTEXT,
    "text.color": TEXT, "grid.color": GRID_C,
    "grid.linewidth": 0.5, "font.family": "DejaVu Sans",
    "axes.titlecolor": TEXT,
})

NS = [17, 19, 20, 21, 31, 32]
UPPER = {17: 153, 19: 190, 20: 211, 21: 232, 31: 498, 32: 531}

# ─────────────────────────────────────────────────────────────────────────────
# Parse results.tsv
# ─────────────────────────────────────────────────────────────────────────────
runs = []
with open("results.tsv") as f:
    reader = csv.DictReader(f, delimiter="\t")
    for row in reader:
        try:
            runs.append({
                "run_id":    int(row["run_id"]),
                "n":         int(row["n"]),
                "live":      int(row["live_cells"]),
                "variant":   row["variant"].strip(),
                "status":    row["status"].strip(),
            })
        except ValueError:
            pass

# sort by run_id
runs.sort(key=lambda r: r["run_id"])

# ─────────────────────────────────────────────────────────────────────────────
# Parse merged_logs.txt for per-query timing data
# (lines like:  [k=149] UNSAT or Timeout (60.04s)
#               [k=147] Found candidate with 147 cells (lazy step 0, 13.03s) )
# Also parse which run a block belongs to and which n it targets.
# ─────────────────────────────────────────────────────────────────────────────
# map run_id -> n  from results.tsv
run_to_n = {r["run_id"]: r["n"] for r in runs}

# Also map run_id -> variant
run_to_variant = {r["run_id"]: r["variant"] for r in runs}

query_records = []  # {run_id, n, mask, k, outcome, time_s, active_cells}

# The log is binary-like; use strings approach
log_text = open("logs/merged_logs.txt", "rb").read().decode("utf-8", errors="replace")

# Split into per-file blocks
blocks = re.split(r"={10,}\r?\nFILE: run_(\d+)\.log\r?\n={10,}", log_text)
# blocks[0] = preamble, then alternating: run_id_str, content, run_id_str, content...
i = 1
while i < len(blocks) - 1:
    rid_str  = blocks[i].strip()
    content  = blocks[i+1]
    i += 2
    try:
        rid = int(rid_str)
    except ValueError:
        continue
    n = run_to_n.get(rid)
    if n is None:
        continue

    # Find iteration/mask lines
    iter_mask_re = re.compile(
        r"\[Iteration\s+(\d+)/\d+\]\s+Mask:\s+(\S+)\s+\(Active cells:\s+(\d+)\)"
    )
    # outcome lines (may follow an iteration line)
    sat_re   = re.compile(r"\[k=(\d+)\]\s+Found candidate.*?(\d+\.\d+)s\)")
    unsat_re = re.compile(r"\[k=(\d+)\]\s+UNSAT or Timeout\s+\((\d+\.\d+)s\)")
    # exhaustive boundary lines (different format)
    exh_sat_re  = re.compile(r"\[Iteration\s+(\d+)/\d+\]\s+Mask:\s+(\S+).*?Found candidate.*?(\d+\.\d+)s\)", re.DOTALL)
    exh_unsat_re= re.compile(r"\[Iteration\s+(\d+)/\d+\]\s+Mask:\s+(\S+).*?UNSAT.*?\((\d+\.\d+)s\)", re.DOTALL)

    # Split content into lines and walk through
    lines = content.split("\n")
    current_mask = None
    current_active = None
    for line in lines:
        m = iter_mask_re.search(line)
        if m:
            current_mask = m.group(2)
            current_active = int(m.group(3))
            continue
        m2 = sat_re.search(line)
        if m2 and current_mask:
            query_records.append({
                "run_id": rid, "n": n, "mask": current_mask,
                "k": int(m2.group(1)), "outcome": "SAT",
                "time_s": float(m2.group(2)),
                "active": current_active or 0,
            })
            current_mask = None
            continue
        m3 = unsat_re.search(line)
        if m3 and current_mask:
            query_records.append({
                "run_id": rid, "n": n, "mask": current_mask,
                "k": int(m3.group(1)), "outcome": "UNSAT",
                "time_s": float(m3.group(2)),
                "active": current_active or 0,
            })
            current_mask = None
            continue

print(f"Parsed {len(query_records)} query records from logs.")

# Classify mask into family
def mask_family(mask_name):
    m = mask_name.lower()
    if m.startswith("rand_blk") or m.startswith("multi"):
        return "Random Multi-Block"
    if m.startswith("ring"):
        return "Ring"
    if m.startswith("quadrant"):
        return "Sector (Quadrant)"
    if m.startswith("band"):
        return "Sector (Band)"
    if m.startswith("wedge"):
        return "Sector (Wedge)"
    if m.startswith("slide") or m.startswith("window"):
        return "Sliding Window"
    return "Other"

for q in query_records:
    q["family"] = mask_family(q["mask"])

# ─────────────────────────────────────────────────────────────────────────────
# FIGURE 1 — Density progression per n across runs
# ─────────────────────────────────────────────────────────────────────────────
fig1, ax1 = plt.subplots(figsize=(9, 5))
fig1.patch.set_facecolor(DARK)
ax1.set_facecolor(PANEL)

for idx, n in enumerate(NS):
    n_runs = [(r["run_id"], r["live"] / n**2 * 100)
              for r in runs if r["n"] == n and r["status"] == "keep"]
    if not n_runs:
        continue
    # build a running-best trajectory (monotone non-decreasing)
    n_runs.sort(key=lambda x: x[0])
    xs, ys = [], []
    best = 0
    for rid, dens in n_runs:
        if dens >= best:
            best = dens
        xs.append(rid)
        ys.append(best)
    ax1.plot(xs, ys, color=ACC[idx], linewidth=2, marker="o",
             markersize=4, label=f"n={n}", zorder=3)
    # annotate final point
    ax1.annotate(f"{ys[-1]:.2f}%", (xs[-1], ys[-1]),
                 textcoords="offset points", xytext=(6, 2),
                 fontsize=7, color=ACC[idx])

# unconstrained ceiling reference line (average ~52%)
ax1.axhline(52.5, color="#ffffff", linewidth=0.6, linestyle="--", alpha=0.3,
            label="~Unconstrained ceiling")

ax1.set_xlabel("Run ID", labelpad=8)
ax1.set_ylabel("Best density so far (%)", labelpad=8)
ax1.set_title("Search Progression: Density Over Runs", fontsize=13, pad=12)
ax1.legend(loc="lower right", framealpha=0.2, fontsize=8)
ax1.grid(True, axis="both", alpha=0.4)
ax1.yaxis.set_major_formatter(matplotlib.ticker.FormatStrFormatter("%.0f%%"))

# annotate phase transitions
phase_labels = [
    (10,  "Core-\nFrozen"),
    (12,  "Sliding\nVLNS"),
    (16,  "Multi-\nMask"),
    (34,  "Small\nGrids"),
    (56,  "Hybrid\nVLNS"),
    (62,  "Exh.\nBoundary"),
]
ymin, ymax = ax1.get_ylim()
for rx, label in phase_labels:
    ax1.axvline(rx, color=GRID_C, linewidth=0.8, linestyle=":", alpha=0.6)
    ax1.text(rx + 0.3, ymin + 2, label, fontsize=6.5, color=SUBTEXT,
             va="bottom", ha="left", linespacing=1.3)

plt.tight_layout(pad=1.5)
fig1.savefig("figures/fig1_density_progression.pdf", dpi=200, bbox_inches="tight")
fig1.savefig("figures/fig1_density_progression.png", dpi=200, bbox_inches="tight")
print("Saved fig1")

# ─────────────────────────────────────────────────────────────────────────────
# FIGURE 2 — Final results table with solve times
# ─────────────────────────────────────────────────────────────────────────────
# Known final solve times from meta_log / walkthrough
final_data = [
    # n, live, density%, gap, final_mask, solve_time_s
    (17, 149, 51.56, 4,  "quadrant_TR",  224.24),
    (19, 183, 50.69, 7,  "band_H_0",     196.38),
    (20, 206, 51.50, 5,  "band_V_0",      99.60),
    (21, 226, 51.25, 6,  "rand_blk_8x3_38",  "—"),
    (31, 486, 50.57, 12, "rand_blk_6x4_46",  "—"),
    (32, 520, 50.78, 11, "ring_d0_w2",     2.11),
]

col_labels = ["n", "Live cells", "n²", "Density", "Gap to\nupper bound",
              "Final mask", "Final query\nsolve time (s)"]
table_vals = []
for (n, live, dens, gap, mask, t) in final_data:
    t_str = f"{t:.2f}" if isinstance(t, float) else t
    table_vals.append([str(n), str(live), str(n*n),
                       f"{dens:.2f}%", str(gap), mask, t_str])

fig2, ax2 = plt.subplots(figsize=(10, 3.2))
fig2.patch.set_facecolor(DARK)
ax2.set_facecolor(DARK)
ax2.axis("off")

tbl = ax2.table(
    cellText=table_vals,
    colLabels=col_labels,
    loc="center",
    cellLoc="center",
)
tbl.auto_set_font_size(False)
tbl.set_fontsize(9)
tbl.scale(1, 2.0)

# Style header
for j in range(len(col_labels)):
    cell = tbl[0, j]
    cell.set_facecolor("#263238")
    cell.set_text_props(color=TEXT, fontweight="bold")
    cell.set_edgecolor(GRID_C)

# Style rows
for i, row in enumerate(table_vals):
    n_val = int(row[0])
    row_color = PANEL if i % 2 == 0 else "#20232f"
    for j in range(len(col_labels)):
        cell = tbl[i+1, j]
        cell.set_facecolor(row_color)
        cell.set_edgecolor(GRID_C)
        cell.set_text_props(color=TEXT)
        # highlight density column
        if j == 3:
            cell.set_text_props(color=ACC[i], fontweight="bold")

ax2.set_title("Verified Connected Still-Life Constructions",
              fontsize=12, pad=10, color=TEXT)

plt.tight_layout(pad=0.5)
fig2.savefig("figures/fig2_results_table.pdf", dpi=200, bbox_inches="tight")
fig2.savefig("figures/fig2_results_table.png", dpi=200, bbox_inches="tight")
print("Saved fig2")

# ─────────────────────────────────────────────────────────────────────────────
# FIGURE 3 — Per-query solve time vs mask family scatter
# ─────────────────────────────────────────────────────────────────────────────
if query_records:
    families = ["Random Multi-Block", "Ring", "Sector (Band)",
                "Sector (Quadrant)", "Sector (Wedge)", "Sliding Window", "Other"]
    fam_colors = {f: ACC[i % len(ACC)] for i, f in enumerate(families)}
    fam_markers = {"SAT": "★", "UNSAT": "·"}

    fig3, axes3 = plt.subplots(2, 3, figsize=(12, 7), sharey=False)
    fig3.patch.set_facecolor(DARK)
    axes_flat = axes3.flatten()

    for idx, n in enumerate(NS):
        ax = axes_flat[idx]
        ax.set_facecolor(PANEL)
        n_queries = [q for q in query_records if q["n"] == n]
        if not n_queries:
            ax.set_title(f"n={n} (no data)", fontsize=9)
            continue

        # jitter x positions by family
        fam_list = sorted(set(q["family"] for q in n_queries))
        fam_x = {f: i for i, f in enumerate(fam_list)}

        sat_qs   = [q for q in n_queries if q["outcome"] == "SAT"]
        unsat_qs = [q for q in n_queries if q["outcome"] == "UNSAT"]

        # UNSAT points (small, grey)
        if unsat_qs:
            ux = [fam_x[q["family"]] + np.random.uniform(-0.3, 0.3) for q in unsat_qs]
            uy = [q["time_s"] for q in unsat_qs]
            ax.scatter(ux, uy, s=6, color="#555577", alpha=0.35, zorder=2, label="UNSAT/Timeout")

        # SAT points (larger, colored, labelled with k)
        if sat_qs:
            sx = [fam_x[q["family"]] + np.random.uniform(-0.2, 0.2) for q in sat_qs]
            sy = [q["time_s"] for q in sat_qs]
            sc = [fam_colors.get(q["family"], ACC[0]) for q in sat_qs]
            ax.scatter(sx, sy, s=55, c=sc, zorder=4, edgecolors="white",
                       linewidths=0.4, label="SAT (improvement found)")
            for xi, yi, q in zip(sx, sy, sat_qs):
                ax.annotate(str(q["k"]),
                            (xi, yi), fontsize=5.5, color="white",
                            ha="center", va="center", zorder=5)

        ax.set_xticks(list(fam_x.values()))
        ax.set_xticklabels([f.replace(" (", "\n(") for f in fam_list],
                           fontsize=6.5, color=SUBTEXT)
        ax.set_title(f"n = {n}", fontsize=10, color=TEXT, pad=6)
        ax.set_ylabel("Z3 query time (s)", fontsize=7, color=SUBTEXT)
        ax.grid(axis="y", alpha=0.3)
        ax.tick_params(colors=SUBTEXT)
        for sp in ax.spines.values():
            sp.set_edgecolor(GRID_C)

    # legend on last panel
    handles = [
        mpatches.Patch(color="#555577", alpha=0.6, label="UNSAT / Timeout"),
        mpatches.Patch(color=ACC[0], label="SAT (improvement)"),
    ]
    axes_flat[-1].legend(handles=handles, loc="upper right",
                         framealpha=0.2, fontsize=8)

    fig3.suptitle("Z3 Query Solve Time by Mask Family\n"
                  "(SAT points annotated with target cell count k)",
                  fontsize=12, y=1.01, color=TEXT)
    plt.tight_layout(pad=1.5)
    fig3.savefig("figures/fig3_mask_scatter.pdf", dpi=200, bbox_inches="tight")
    fig3.savefig("figures/fig3_mask_scatter.png", dpi=200, bbox_inches="tight")
    print("Saved fig3")
else:
    print("No query records found — skipping fig3")

# ─────────────────────────────────────────────────────────────────────────────
# FIGURE 4 — Mask family schematic on a 10×10 example grid
# ─────────────────────────────────────────────────────────────────────────────
N_EX = 10  # example grid size

def draw_grid_base(ax, N, title):
    ax.set_facecolor(PANEL)
    ax.set_xlim(0, N); ax.set_ylim(0, N)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=8.5, color=TEXT, pad=5)
    ax.axis("off")
    # draw grid lines
    for i in range(N+1):
        ax.axhline(i, color=GRID_C, linewidth=0.4)
        ax.axvline(i, color=GRID_C, linewidth=0.4)

def fill_cells(ax, cells, color, alpha=0.7):
    for (r, c) in cells:
        ax.add_patch(Rectangle((c, N_EX - r - 1), 1, 1,
                                facecolor=color, alpha=alpha, zorder=3))

def cells_rect(r0, c0, h, w, N=N_EX):
    return [(r, c) for r in range(r0, min(r0+h, N))
                   for c in range(c0, min(c0+w, N))]

def cells_ring(d, width, N=N_EX):
    cells = set()
    for r in range(N):
        for c in range(N):
            dist = min(r, c, N-1-r, N-1-c)
            if d <= dist < d + width:
                cells.add((r, c))
    return cells

def cells_quadrant(which, N=N_EX, overlap=1):
    mid = N // 2
    if which == "TL": return [(r,c) for r in range(0, mid+overlap) for c in range(0, mid+overlap)]
    if which == "TR": return [(r,c) for r in range(0, mid+overlap) for c in range(mid-overlap, N)]
    if which == "BL": return [(r,c) for r in range(mid-overlap, N) for c in range(0, mid+overlap)]
    if which == "BR": return [(r,c) for r in range(mid-overlap, N) for c in range(mid-overlap, N)]
    return []

def cells_band_h(band, N=N_EX, n_bands=4, overlap=1):
    h = N // n_bands
    r0 = max(0, band * h - overlap)
    r1 = min(N, (band+1) * h + overlap)
    return [(r, c) for r in range(r0, r1) for c in range(N)]

def cells_wedge(which, N=N_EX):
    cells = []
    for r in range(N):
        for c in range(N):
            # top wedge: above main diagonal
            if which == "top"   and r <= c and r + c <= N - 1: cells.append((r,c))
            if which == "right" and r <= c and r + c >= N - 1: cells.append((r,c))
            if which == "bot"   and r >= c and r + c >= N - 1: cells.append((r,c))
            if which == "left"  and r >= c and r + c <= N - 1: cells.append((r,c))
    return cells

mask_panels = [
    ("Rectangular\nSliding Window",
     lambda: cells_rect(2, 3, 4, 4),
     ACC[0]),
    ("Random\nMulti-Block",
     lambda: cells_rect(0, 0, 4, 4) + cells_rect(5, 5, 4, 4) + cells_rect(1, 6, 3, 3),
     ACC[1]),
    ("Ring (width 1)\nd=0",
     lambda: cells_ring(0, 1),
     ACC[2]),
    ("Ring (width 2)\nd=0",
     lambda: cells_ring(0, 2),
     ACC[3]),
    ("Sector:\nQuadrant TR",
     lambda: cells_quadrant("TR"),
     ACC[4]),
    ("Sector:\nHorizontal Band",
     lambda: cells_band_h(0),
     ACC[5]),
    ("Sector:\nDiagonal Wedge",
     lambda: cells_wedge("right"),
     ACC[0]),
    ("Hybrid VLNS\n(ring + sector + block)",
     lambda: list(set(list(cells_ring(0, 1)) + cells_band_h(3) + cells_rect(3, 3, 4, 4))),
     ACC[1]),
]

fig4, axes4 = plt.subplots(2, 4, figsize=(12, 6.5))
fig4.patch.set_facecolor(DARK)

for i, (title, cell_fn, color) in enumerate(mask_panels):
    ax = axes4[i // 4][i % 4]
    draw_grid_base(ax, N_EX, title)
    cells = cell_fn()
    fill_cells(ax, cells, color, alpha=0.65)
    # count
    ax.text(N_EX - 0.15, 0.15, f"{len(cells)} cells",
            ha="right", va="bottom", fontsize=6.5, color=color, zorder=6)

fig4.suptitle("Mask Family Schematics (10 × 10 example grid)",
              fontsize=13, color=TEXT, y=1.01)
plt.tight_layout(pad=1.2, h_pad=1.5, w_pad=1.0)
fig4.savefig("figures/fig4_mask_diagram.pdf", dpi=200, bbox_inches="tight")
fig4.savefig("figures/fig4_mask_diagram.png", dpi=200, bbox_inches="tight")
print("Saved fig4")

print("\nAll figures saved to figures/")