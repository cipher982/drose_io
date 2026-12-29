#!/usr/bin/env -S uv run --with matplotlib --with numpy python
"""Regenerate figures for the VLA wrist-camera gripper cliff and spatial basins post.

Primary data source (local audited research archive, vision-graft-bench commit 7a895a2):
  ~/git/vision-graft-bench/results/learn_to_miss/exp5_gripper_cliff/gripper_cliff_*.json
  ~/git/vision-graft-bench/results/learn_to_miss/exp5c_state_vs_vision/exp5c_pi05_2x2.json
  ~/git/vision-graft-bench/results/learn_to_miss/exp4_audit12/audit12_analysis_5vla.json
  ~/git/vision-graft-bench/results/learn_to_miss/exp2/spatial_basin_summary_5pol.json

Usage:
  uv run --with matplotlib --with numpy python scripts/figures/vla-gripper-and-basins.py
"""
from __future__ import annotations

import json
import os
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import numpy as np

ARCHIVE = pathlib.Path(
    os.environ.get(
        "VLA_RESEARCH_DIR",
        str(pathlib.Path.home() / "git" / "vision-graft-bench" / "results" / "learn_to_miss"),
    )
)
POST_DIR = pathlib.Path("content/blog/when-a-robot-ignores-its-own-gripper-sensor")
FIG_DIR = POST_DIR / "assets" / "figures"

BG = "#faf9f7"
INK = "#1f2937"
MUTED = "#6b7280"
GRID = "#d1d5db"
TEAL = "#0f766e"
ORANGE = "#d95f02"
INDIGO = "#4f46e5"
ROSE = "#be123c"
SLATE = "#475569"
BLUE = "#2563eb"

POL_ORDER = ["vla_jepa", "xvla", "pi05", "smolvla", "smolvla_plus"]
POL_LABELS = {
    "vla_jepa": "VLA-JEPA",
    "xvla": "X-VLA",
    "pi05": "pi0.5",
    "smolvla": "SmolVLA",
    "smolvla_plus": "SmolVLA-Plus",
}
POL_COLORS = {
    "vla_jepa": TEAL,
    "xvla": BLUE,
    "pi05": ROSE,
    "smolvla": ORANGE,
    "smolvla_plus": INDIGO,
}
TASK_PRETTY = {
    "obj0_soup": "Object: Soup can",
    "obj1_cheese": "Object: Cream cheese",
    "obj2_dressing": "Object: Salad dressing",
    "obj3_bbq": "Object: BBQ sauce",
    "obj4_ketchup": "Object: Ketchup",
    "sp0_bowl_between": "Spatial: Bowl (between)",
    "sp2_bowl_center": "Spatial: Bowl (center)",
    "goal1_bowl_stove": "Goal: Bowl to stove",
    "goal2_wine_cab": "Goal: Wine to cabinet",
    "goal4_bowl_cab": "Goal: Bowl to cabinet",
    "l10_0_soup_tomato": "Long-10: Soup & tomato",
    "l10_4_white_mug": "Long-10: White & yellow mugs",
}
BASIN_TASK_NAMES = {
    "obj0_soup": "Alphabet soup can",
    "sp0_bowl_between": "Bowl (between plate & ramekin)",
    "sp2_bowl_center": "Bowl (open table center)",
}


def apply_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": BG,
        "axes.facecolor": BG,
        "axes.edgecolor": "#4b5563",
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
        "font.size": 10.8,
        "axes.titlesize": 11.6,
        "axes.titleweight": "bold",
    })


def make_gripper_cliff_figure() -> pathlib.Path:
    """Two-panel hero figure: 5-VLA clean-start gripper sweep + 2x2 causal state vs vision splice on pi0.5."""
    cliffs = {}
    for p in POL_ORDER:
        cliffs[p] = json.loads((ARCHIVE / "exp5_gripper_cliff" / f"gripper_cliff_{p}.json").read_text())
    exp5c = json.loads((ARCHIVE / "exp5c_state_vs_vision" / "exp5c_pi05_2x2.json").read_text())

    widths = [36.0, 38.0, 38.73, 39.40, 39.86, 40.0]
    openings = [2.0 * w for w in widths]
    w_keys = [f"{w:.2f}mm" for w in widths]

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.5), dpi=170)

    # Panel A: 1D open-gripper sweep across 5 VLAs on pristine soup can starts
    ax = axes[0]
    ax.axvspan(77.46, 78.80, color="#fecdd3", alpha=0.55, label="+1.34 mm opening step")
    ax.axvline(77.46, color=INK, ls="--", lw=1.2, label="LIBERO default (77.46 mm)")
    markers = {"vla_jepa": "s", "xvla": "^", "pi05": "o", "smolvla": "D", "smolvla_plus": "v"}
    offsets = {"vla_jepa": 0.8, "xvla": -0.8, "pi05": 0.0, "smolvla": 0.0, "smolvla_plus": 0.0}
    for p in POL_ORDER:
        ys = [cliffs[p]["by_task"]["obj0_soup"][k]["pct"] + offsets[p] for k in w_keys]
        lw = 3.0 if p == "pi05" else (2.2 if p == "smolvla_plus" else 1.8)
        z = 5 if p in ("pi05", "smolvla_plus") else 3
        ax.plot(openings, ys, marker=markers[p], lw=lw, ms=6.5, color=POL_COLORS[p], label=POL_LABELS[p], zorder=z)

    ax.annotate(
        "At +1.34 mm (78.80 mm):\npi0.5 drops 100% -> 10% (n=10)",
        xy=(78.80, 10),
        xytext=(72.0, 29),
        arrowprops=dict(arrowstyle="->", color=ROSE, lw=1.8),
        fontsize=9.0,
        fontweight="bold",
        color=ROSE,
        bbox=dict(boxstyle="round,pad=0.35", fc="#fff1f2", ec=ROSE, lw=1.0),
    )
    ax.set_xlabel("Initial total gripper opening (mm, 2 x per-finger joint)")
    ax.set_ylabel("Clean-start task success (%)")
    ax.set_ylim(-5, 108)
    ax.set_xlim(71.6, 80.4)
    ax.set_title("A. Clean-start gripper sweep (soup can, 5 VLAs)", loc="left", pad=10)
    ax.grid(color=GRID, ls="--", alpha=0.65)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(fontsize=8.2, loc="lower left", frameon=True, facecolor=BG, edgecolor=GRID, ncol=2)

    # Panel B: 2x2 causal state-only vs vision-only decoupling on pi0.5 (n=40: 20 scenes x 2 seeds)
    ax = axes[1]
    conds = exp5c["conditions"]
    c_order = [
        ("default_38.73",     "Default\n77.46 mm"),
        ("state_only_39.40",  "State\n+1.34 mm"),
        ("vision_only_39.40", "Vision\n+1.34 mm"),
        ("both_39.40",        "Both\n+1.34 mm"),
        ("state_only_39.86",  "State\n+2.26 mm"),
        ("vision_only_39.86", "Vision\n+2.26 mm"),
        ("both_39.86",        "Both\n+2.26 mm"),
    ]
    vals = [conds[k]["pct"] for k, _ in c_order]
    dys = [conds[k]["step0_action_mean"][1] for k, _ in c_order]
    lbls = [l for _, l in c_order]
    cols = [TEAL, BLUE, ROSE, "#881337", BLUE, ROSE, "#881337"]
    x = np.arange(len(c_order))
    ax.bar(x, vals, color=cols, edgecolor=INK, lw=0.7, width=0.66, zorder=3)
    for xi, v, dy in zip(x, vals, dys):
        ax.text(xi, v + 2.2, f"{v:.1f}%\ndy={dy:+.2f}", ha="center", va="bottom", fontsize=8.2, fontweight="bold", color=INK)
    ax.set_xticks(x)
    ax.set_xticklabels(lbls, fontsize=8.5)
    ax.set_ylim(0, 114)
    ax.set_ylabel("pi0.5 soup can success (%, n=40)")
    ax.set_title("B. 2x2 causal state vs. vision splice on pi0.5 (20 scenes x 2 seeds)", loc="left", pad=10)
    ax.grid(axis="y", color=GRID, ls="--", alpha=0.65, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout(w_pad=2.4)
    out = FIG_DIR / "gripper-visual-cliff.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=170, facecolor=BG)
    plt.close(fig)
    return out


def make_audit12_figure() -> pathlib.Path:
    """Two-panel 12-task, 4-suite spatial audit (0 cm clean vs +-6 cm displaced, 520-step libero_10)."""
    data = json.loads((ARCHIVE / "exp4_audit12" / "audit12_analysis_5vla.json").read_text())
    pols = [p for p in POL_ORDER if p in data["policies"]]
    per_task = data["per_task"]
    tasks = list(per_task.keys())

    mat_c = np.full((len(tasks), len(pols)), np.nan)
    mat_o = np.full((len(tasks), len(pols)), np.nan)
    ylabels = []
    for ri, t in enumerate(tasks):
        span = per_task[t]["spawn_span_cm"]
        ylabels.append(f"{TASK_PRETTY.get(t, t)}\n(spawn {span[0]:.1f}x{span[1]:.1f} cm)")
        for ci, p in enumerate(pols):
            mat_c[ri, ci] = per_task[t]["policies"][p]["center_pct"]
            mat_o[ri, ci] = per_task[t]["policies"][p]["off6cm_pct"]

    macro_c = np.array([[data["macro"][p]["macro_center_pct"] for p in pols]])
    macro_o = np.array([[data["macro"][p]["macro_off6cm_pct"] for p in pols]])
    mat_c = np.vstack([mat_c, macro_c])
    mat_o = np.vstack([mat_o, macro_o])
    ylabels.append("MACRO AVERAGE\n(12 tasks, 4 suites)")

    fig, axes = plt.subplots(1, 2, figsize=(13.6, 8.2), sharey=True, dpi=170)
    cmap = plt.cm.RdYlGn
    titles = ["A. Clean LIBERO spawn (0 cm)", "B. 6 cm off-center (bit-identical robot pose)"]

    for ax, mat, ttl in zip(axes, [mat_c, mat_o], titles):
        im = ax.imshow(mat, vmin=0, vmax=100, cmap=cmap, aspect="auto")
        ax.set_title(ttl, loc="left", pad=10)
        ax.set_xticks(range(len(pols)))
        xlabels = ["SmolVLA\nPlus" if p == "smolvla_plus" else POL_LABELS[p] for p in pols]
        ax.set_xticklabels(xlabels, fontsize=9.6, fontweight="bold")
        for r in range(mat.shape[0]):
            for c in range(mat.shape[1]):
                v = mat[r, c]
                col = "white" if (v < 28 or v > 78) else INK
                fw = "bold" if r == len(tasks) else "normal"
                ax.text(c, r, f"{v:.1f}%", ha="center", va="center", fontsize=8.9, fontweight=fw, color=col)
        ax.axhline(len(tasks) - 0.5, color=INK, lw=2.2)
        for div in [4.5, 6.5, 9.5]:
            ax.axhline(div, color="#334155", lw=1.1, ls="--")

    axes[0].set_yticks(range(len(ylabels)))
    axes[0].set_yticklabels(ylabels, fontsize=8.7)
    cbar_ax = fig.add_axes([0.92, 0.11, 0.017, 0.78])
    cbar = fig.colorbar(im, cax=cbar_ax)
    cbar.set_label("Closed-loop task success (%)", fontweight="bold")

    plt.subplots_adjust(left=0.22, right=0.90, top=0.92, bottom=0.08, wspace=0.07)
    out = FIG_DIR / "audit12-spatial-split.png"
    fig.savefig(out, dpi=170, facecolor=BG)
    plt.close(fig)
    return out


def make_spatial_basins_figure() -> pathlib.Path:
    """3x5 dense 2D tabletop recovery basin heatmaps (-12..+12 cm) overlaid with 50-init spawn boxes."""
    data = json.loads((ARCHIVE / "exp2" / "spatial_basin_summary_5pol.json").read_text())
    meta = data["meta"]
    policies = [p for p in POL_ORDER if p in data["policies"]]
    rows = data["rows"]
    grid_cm = sorted(meta["grid_cm"])
    tasks = ["obj0_soup", "sp0_bowl_between", "sp2_bowl_center"]

    fig, axes = plt.subplots(len(tasks), len(policies), figsize=(14.4, 8.8), dpi=160, squeeze=False)
    step = grid_cm[1] - grid_cm[0]
    extent = [grid_cm[0] - step / 2, grid_cm[-1] + step / 2, grid_cm[0] - step / 2, grid_cm[-1] + step / 2]

    cmap = plt.cm.RdYlGn.copy()
    cmap.set_bad(color="#cbd5e1")

    for ri, lbl in enumerate(tasks):
        sbox = meta["tasks"][lbl]["spawn_box"]
        bx0 = 100.0 * (sbox["x_min"] - sbox["x_med"])
        bw = 100.0 * (sbox["x_max"] - sbox["x_min"])
        by0 = 100.0 * (sbox["y_min"] - sbox["y_med"])
        bh = 100.0 * (sbox["y_max"] - sbox["y_min"])

        for ci, pol in enumerate(policies):
            ax = axes[ri, ci]
            mat = np.full((len(grid_cm), len(grid_cm)), np.nan)
            for iy, dy in enumerate(grid_cm):
                for ix, dx in enumerate(grid_cm):
                    vals = [r[f"succ_{pol}"] for r in rows if r["label"] == lbl and abs(r["dx_cm"] - dx) < 0.1 and abs(r["dy_cm"] - dy) < 0.1]
                    if vals:
                        mat[iy, ix] = 100.0 * float(np.mean(vals))
            im = ax.imshow(mat, origin="lower", extent=extent, vmin=0, vmax=100, cmap=cmap, interpolation="nearest")
            w_draw, h_draw = max(bw, 1.8), max(bh, 1.8)
            x_draw = bx0 if bw >= 1.8 else (bx0 + bw / 2.0 - w_draw / 2.0)
            y_draw = by0 if bh >= 1.8 else (by0 + bh / 2.0 - h_draw / 2.0)
            ax.add_patch(patches.Rectangle((x_draw, y_draw), w_draw, h_draw, lw=2.0, ec="#06b6d4", fc="none", ls="--", zorder=5))
            for iy, dy in enumerate(grid_cm):
                for ix, dx in enumerate(grid_cm):
                    v = mat[iy, ix]
                    if np.isnan(v):
                        ax.text(dx, dy, "X", ha="center", va="center", fontsize=6.5, color=SLATE)
                    else:
                        col = "white" if (v < 25 or v > 80) else INK
                        ax.text(dx, dy, f"{v:.0f}", ha="center", va="center", fontsize=7.0, fontweight="bold", color=col)
            if ri == 0:
                ax.set_title(POL_LABELS[pol], fontsize=10.5, pad=7)
            if ci == 0:
                ax.set_ylabel(f"{BASIN_TASK_NAMES[lbl]}\ndy from spawn (cm)", fontsize=8.8, fontweight="bold")
            if ri == len(tasks) - 1:
                ax.set_xlabel("dx from spawn (cm)", fontsize=8.5)
            ax.set_xticks(grid_cm)
            ax.set_yticks(grid_cm)
            ax.tick_params(labelsize=7.2)

    cbar_ax = fig.add_axes([0.925, 0.10, 0.016, 0.80])
    cbar = fig.colorbar(im, cax=cbar_ax)
    cbar.set_label("Closed-loop recovery success (%)", fontweight="bold")
    plt.subplots_adjust(left=0.085, right=0.905, top=0.93, bottom=0.08, wspace=0.14, hspace=0.20)
    out = FIG_DIR / "spatial-basins-5vla.png"
    fig.savefig(out, dpi=160, facecolor=BG)
    plt.close(fig)
    return out


def main() -> None:
    apply_style()
    for fn in (make_gripper_cliff_figure, make_audit12_figure, make_spatial_basins_figure):
        p = fn()
        from PIL import Image
        im = Image.open(p)
        print(f"Generated {p} ({im.size[0]}x{im.size[1]})")


if __name__ == "__main__":
    main()
