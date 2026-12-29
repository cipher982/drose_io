#!/usr/bin/env -S uv run --with matplotlib --with numpy --with pillow python
"""Regenerate figures for the 'When a Robot Ignores Its Own Gripper Sensor' post.

Primary data source (local audited research archive, vision-graft-bench):
  ~/git/vision-graft-bench/results/learn_to_miss/exp5d_causal_replan/exp5d_pi05.json
  ~/git/vision-graft-bench/results/learn_to_miss/exp5d_causal_replan/exp5d_smolvla.json
  ~/git/vision-graft-bench/results/learn_to_miss/exp5d_causal_replan/exp5d_smolvla_plus.json
  ~/git/vision-graft-bench/results/learn_to_miss/exp5d_causal_replan/frames/wrist_default_7746.png
  ~/git/vision-graft-bench/results/learn_to_miss/exp5d_causal_replan/frames/wrist_wider_7880.png

Usage:
  uv run --with matplotlib --with numpy --with pillow python scripts/figures/vla-gripper-and-basins.py
"""
from __future__ import annotations

import json
import math
import os
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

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
DARK_ROSE = "#881337"
BLUE = "#2563eb"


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
        "axes.titlesize": 11.4,
        "axes.titleweight": "bold",
    })


def wilson_ci_pct(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval in percentage points."""
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z / denom) * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)
    return max(0.0, 100.0 * (center - half)), min(100.0, 100.0 * (center + half))


def make_wrist_diff_hero() -> pathlib.Path:
    """Hero figure: actual side-by-side wrist camera frames (77.46 vs 78.80 mm) + amplified pixel diff."""
    d5d = json.loads((ARCHIVE / "exp5d_causal_replan" / "exp5d_pi05.json").read_text())
    fdir = ARCHIVE / "exp5d_causal_replan" / "frames"
    img_def = np.array(Image.open(fdir / "wrist_default_7746.png").convert("RGB"))
    img_wid = np.array(Image.open(fdir / "wrist_wider_7880.png").convert("RGB"))
    diff = np.abs(img_def.astype(np.float32) - img_wid.astype(np.float32)).max(axis=-1)

    # Darkened grayscale base + glowing crimson overlay on changed pixels so the 1.28% strip jumps out!
    gray = (0.299 * img_def[..., 0] + 0.587 * img_def[..., 1] + 0.114 * img_def[..., 2]) * 0.35
    overlay = np.stack([gray, gray, gray], axis=-1).astype(np.float32)
    mask = diff > 0
    strength = np.clip(diff / 40.0, 0.35, 1.0)
    overlay[mask, 0] = 245.0 * strength[mask] + overlay[mask, 0] * (1.0 - strength[mask])
    overlay[mask, 1] = 25.0 * strength[mask] + overlay[mask, 1] * (1.0 - strength[mask])
    overlay[mask, 2] = 65.0 * strength[mask] + overlay[mask, 2] * (1.0 - strength[mask])
    overlay_u8 = np.clip(overlay, 0, 255).astype(np.uint8)

    pix = d5d["diagnostics"]["pixel_diffs_7746_vs_7880"]["wrist_image2"]
    def_pct = d5d["conditions"]["default_50"]["pct"]
    wr_pct = d5d["conditions"]["wrist_img_only_50"]["pct"]

    fig, axes = plt.subplots(1, 3, figsize=(13.2, 4.7), dpi=170)
    panels = [
        (img_def, f"Default wrist view (77.46 mm)\npi0.5 success: {def_pct:.1f}% (37/40)"),
        (img_wid, f"+1.34 mm wider wrist view (78.80 mm)\nWrist-only swap: {wr_pct:.1f}% (9/40)"),
        (overlay_u8, f"Amplified pixel diff (crimson)\n{pix['changed_px']:,} / {pix['total_px']:,} px ({pix['changed_pct']:.2f}%)"),
    ]
    for ax, (im, ttl) in zip(axes, panels):
        ax.imshow(im)
        ax.set_title(ttl, pad=8, fontsize=10.8)
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_edgecolor("#4b5563")
            sp.set_linewidth(1.0)

    # Subtle arrow in Panel C pointing to the glowing fingertip edges at bottom
    axes[2].annotate(
        "1-2 px shift along\nopen fingertips",
        xy=(56, 206),
        xytext=(58, 128),
        arrowprops=dict(arrowstyle="->", color="#fef08a", lw=1.8),
        fontsize=9.2,
        fontweight="bold",
        color="#fef08a",
        bbox=dict(boxstyle="round,pad=0.3", fc="#111827", ec="#fef08a", alpha=0.88),
    )

    plt.subplots_adjust(left=0.02, right=0.98, top=0.83, bottom=0.03, wspace=0.08)
    out = FIG_DIR / "wrist-camera-diff.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=170, facecolor=BG)
    plt.close(fig)
    return out


def make_causal_isolation_figure() -> pathlib.Path:
    """5-bar pure causal isolation on identical simulator physics (pi0.5, 50 blind steps, n=40, 95% Wilson CIs)."""
    d5d = json.loads((ARCHIVE / "exp5d_causal_replan" / "exp5d_pi05.json").read_text())
    conds = d5d["conditions"]
    order = [
        ("default_50",           "Default\n(77.46 mm)",            TEAL),
        ("overhead_img_only_50", "Overhead camera\nonly (+1.34 mm)", BLUE),
        ("state_closed_only_50", "Closed gripper\nsensor (0.00 mm!)", INDIGO),
        ("wrist_img_only_50",    "Wrist camera\nonly (+1.34 mm)",  ROSE),
        ("wider_real_50",        "Real wider\ngripper (+1.34 mm)", DARK_ROSE),
    ]

    fig, ax = plt.subplots(figsize=(10.6, 5.1), dpi=170)
    x = np.arange(len(order))
    vals, lo_e, hi_e, cols, lbls, dys = [], [], [], [], [], []
    for k, lbl, col in order:
        c = conds[k]
        v = c["pct"]
        lo, hi = wilson_ci_pct(c["succ"], c["n"])
        vals.append(v)
        lo_e.append(v - lo)
        hi_e.append(hi - v)
        cols.append(col)
        lbls.append(lbl)
        dys.append(c["step0_action_mean"][1])

    ax.bar(x, vals, color=cols, edgecolor=INK, lw=0.8, width=0.58, zorder=3)
    ax.errorbar(x, vals, yerr=[lo_e, hi_e], fmt="none", ecolor=INK, elinewidth=1.6, capsize=5, zorder=4)
    for xi, v, he, dy in zip(x, vals, hi_e, dys):
        ax.text(xi, v + he + 2.2, f"{v:.1f}%\ndy0={dy:+.2f}", ha="center", va="bottom", fontsize=9.2, fontweight="bold", color=INK)

    ax.set_xticks(x)
    ax.set_xticklabels(lbls, fontsize=9.5)
    ax.set_ylim(0, 118)
    ax.set_ylabel("pi0.5 soup can success (%, n=40, 95% Wilson CI)")
    ax.set_title("Step-0 causal isolation on identical simulator physics (pi0.5, 50-step chunk, 20 scenes x 2 seeds)", loc="left", pad=12)
    ax.grid(axis="y", color=GRID, ls="--", alpha=0.65, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    out = FIG_DIR / "causal-isolation-pi05.png"
    fig.savefig(out, dpi=170, facecolor=BG)
    plt.close(fig)
    return out


def make_replan_cure_figure() -> pathlib.Path:
    """Two-panel 50-vs-10 blind-step crossover across pi0.5, SmolVLA, and SmolVLA-Plus (n=40 per bar, 95% Wilson CIs)."""
    d_pi = json.loads((ARCHIVE / "exp5d_causal_replan" / "exp5d_pi05.json").read_text())["conditions"]
    d_sm = json.loads((ARCHIVE / "exp5d_causal_replan" / "exp5d_smolvla.json").read_text())["conditions"]
    d_sp = json.loads((ARCHIVE / "exp5d_causal_replan" / "exp5d_smolvla_plus.json").read_text())["conditions"]

    models = [
        ("pi0.5\n(default: 50 steps)",        d_pi, "default_50", "wider_real_50", "default_replan10", "wider_real_replan10"),
        ("SmolVLA\n(default: 10 steps)",      d_sm, "default_50", "wider_50",      "default_10",       "wider_10"),
        ("SmolVLA-Plus\n(default: 50 steps)", d_sp, "default_50", "wider_50",      "default_10",       "wider_10"),
    ]

    fig, axes = plt.subplots(1, 2, figsize=(12.6, 5.1), sharey=True, dpi=170)
    x = np.arange(len(models))
    w = 0.34

    configs = [
        (axes[0], "A. 50 blind actions between looks (all 3 crash)", 2, 3),
        (axes[1], "B. 10 actions between looks (all 3 recover)", 4, 5),
    ]
    for ax, ttl, idx_def, idx_wid in configs:
        d_vals, d_lo, d_hi = [], [], []
        w_vals, w_lo, w_hi = [], [], []
        for row in models:
            cd = row[1][row[idx_def]]
            cw = row[1][row[idx_wid]]
            d_vals.append(cd["pct"])
            lo, hi = wilson_ci_pct(cd["succ"], cd["n"])
            d_lo.append(cd["pct"] - lo)
            d_hi.append(hi - cd["pct"])

            w_vals.append(cw["pct"])
            lo, hi = wilson_ci_pct(cw["succ"], cw["n"])
            w_lo.append(cw["pct"] - lo)
            w_hi.append(hi - cw["pct"])

        ax.bar(x - w / 2, d_vals, width=w, color=TEAL, edgecolor=INK, lw=0.8, label="Default opening (77.46 mm)", zorder=3)
        ax.errorbar(x - w / 2, d_vals, yerr=[d_lo, d_hi], fmt="none", ecolor=INK, elinewidth=1.5, capsize=4, zorder=4)
        ax.bar(x + w / 2, w_vals, width=w, color=ROSE, edgecolor=INK, lw=0.8, label="+1.34 mm wider (78.80 mm)", zorder=3)
        ax.errorbar(x + w / 2, w_vals, yerr=[w_lo, w_hi], fmt="none", ecolor=INK, elinewidth=1.5, capsize=4, zorder=4)

        for xi, dv, dhe, wv, whe in zip(x, d_vals, d_hi, w_vals, w_hi):
            ax.text(xi - w / 2, dv + dhe + 2.0, f"{dv:.1f}%", ha="center", va="bottom", fontsize=9.0, fontweight="bold", color=TEAL)
            ax.text(xi + w / 2, wv + whe + 2.0, f"{wv:.1f}%", ha="center", va="bottom", fontsize=9.0, fontweight="bold", color=ROSE)

        ax.set_xticks(x)
        ax.set_xticklabels([m[0] for m in models], fontsize=9.5)
        ax.set_ylim(0, 116)
        ax.set_title(ttl, loc="left", pad=10)
        ax.grid(axis="y", color=GRID, ls="--", alpha=0.65, zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

    axes[0].set_ylabel("Soup can success (%, n=40, 95% Wilson CI)")
    axes[1].legend(fontsize=8.8, loc="lower right", frameon=True, facecolor=BG, edgecolor=GRID)
    plt.tight_layout(w_pad=2.0)
    out = FIG_DIR / "replan-horizon-cure.png"
    fig.savefig(out, dpi=170, facecolor=BG)
    plt.close(fig)
    return out


def main() -> None:
    apply_style()
    for fn in (make_wrist_diff_hero, make_causal_isolation_figure, make_replan_cure_figure):
        p = fn()
        im = Image.open(p)
        print(f"Generated {p} ({im.size[0]}x{im.size[1]})")


if __name__ == "__main__":
    main()
