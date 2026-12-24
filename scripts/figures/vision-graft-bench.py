#!/usr/bin/env -S uv run --with matplotlib --with numpy python
"""Regenerate the three figures for the Vision Graft Bench blog post.

Primary data source:
  https://github.com/cipher982/vision-graft-bench (commit 2682452)
  - results/m3_val147_10hz_adjudication/summary_m3_val147_10hz.json
  - results/summary_step3_a2_3seed_dev60.json
  - results/fig7_dev60_3scene_telemetry.json
  - scripts/reproduce_all_tables.py (verified Tier 1 & Tier 2 outputs)

Usage:
  uv run --with matplotlib --with numpy python scripts/figures/vision-graft-bench.py
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import urllib.request

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT_DIR = pathlib.Path("content/blog/vision-grafting-in-closed-loop-driving/assets/figures")
PINNED_COMMIT = "2682452"
RAW_BASE = f"https://raw.githubusercontent.com/cipher982/vision-graft-bench/{PINNED_COMMIT}"
LOCAL_PUBLIC_REPO = pathlib.Path.home() / "git" / "vision-graft-bench-public"

BG = "#faf9f7"
INK = "#1f2937"
MUTED = "#6b7280"
GRID = "#d1d5db"
TEAL = "#1b9e77"
ORANGE = "#d95f02"
SLATE = "#7570b3"
ROSE = "#d6336c"
BLUE = "#2b6cb0"
GRAY = "#9ca3af"


def apply_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": BG,
        "axes.facecolor": BG,
        "axes.edgecolor": "#4b5563",
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
        "text.color": INK,
        "font.size": 11.5,
        "axes.titlesize": 12.5,
        "axes.titleweight": "bold",
    })


def load_json(rel_path: str) -> dict:
    local_p = LOCAL_PUBLIC_REPO / rel_path
    if local_p.exists():
        return json.loads(local_p.read_text(encoding="utf-8"))
    url = f"{RAW_BASE}/{rel_path}"
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def make_val147_figure() -> pathlib.Path:
    """Sealed val-147 (n=147, 10 Hz, 3 seeds): nominal transfer vs KickPulse gap."""
    # Exact verified values from reproduce_all_tables.py & summary_m3_val147_10hz.json
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.1), dpi=170)

    # Panel A: Nominal vs KickPulse Ratio to Native (%)
    ax = axes[0]
    labels = ["Nominal\n(Matched)", "KickPulse\n(Live)", "KickPulse\n(Blind Replay)"]
    vals = [80.53, 59.48, 14.39]
    yerr_lo = [80.53 - 73.99, 59.48 - 50.19, 14.39 - 7.80]
    yerr_hi = [87.05 - 80.53, 69.32 - 59.48, 21.30 - 14.39]
    seed_pts = [
        [79.77, 82.45, 79.37],
        [59.56, 56.27, 62.61],
        [13.86, 15.86, 13.45],
    ]
    colors = [ORANGE, ROSE, GRAY]
    x = np.arange(len(labels))
    bars = ax.bar(x, vals, width=0.52, color=colors, edgecolor="#374151", lw=0.8, alpha=0.92, zorder=3)
    ax.errorbar(x, vals, yerr=[yerr_lo, yerr_hi], fmt="none", ecolor="#111827", elinewidth=1.4, capsize=4, zorder=4)
    markers = ["o", "s", "^"]
    offsets = [-0.09, 0.0, 0.09]
    for xi, pts in enumerate(seed_pts):
        for pt, mk, dx in zip(pts, markers, offsets):
            ax.scatter([xi + dx], [pt], color="#111827", marker=mk, s=28, zorder=5)
    ax.axhline(100.0, color=TEAL, ls="--", lw=1.4, zorder=2, label="Native Springbok 10 Hz (100%)")
    for bar, v, hi in zip(bars, vals, yerr_hi):
        ax.text(bar.get_x() + bar.get_width() / 2, v + hi + 2.5, f"{v:.1f}%", ha="center", va="bottom", fontweight="bold", fontsize=11)
    ax.annotate(
        "Paired ratio drop:\n+21.05 pp\n95% CI [+10.60, +31.24]\n0 / 10,000 <= 0",
        xy=(1.26, 61.0), xytext=(1.42, 77.0),
        fontsize=9.5, fontweight="bold", color="#9f1239",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#fff1f2", edgecolor="#be123c", lw=1.0),
        arrowprops=dict(arrowstyle="->", color="#be123c", lw=1.2),
    )
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Closed-loop score relative to Native (%)")
    ax.set_ylim(0, 116)
    ax.set_title("A. Sealed val-147: Nominal vs KickPulse Ratio")
    ax.grid(axis="y", color=GRID, ls=":", lw=0.8, zorder=0)
    ax.legend(loc="lower left", frameon=True, facecolor=BG, fontsize=9.5)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    # Panel B: Raw scores across Native, Matched, Deranged, and KickPulse Live/Replay
    ax = axes[1]
    groups = ["Native\nNominal", "Graft\nMatched", "Graft\nDeranged", "Native\nKick Live", "Graft\nKick Live", "Graft\nKick Replay"]
    gvals = [0.7998, 0.6441, 0.1684, 0.6483, 0.3856, 0.0933]
    gcols = [TEAL, ORANGE, GRAY, "#2ca25f", ROSE, "#cbd5e1"]
    xg = np.arange(len(groups))
    gbars = ax.bar(xg, gvals, width=0.58, color=gcols, edgecolor="#374151", lw=0.8, alpha=0.92, zorder=3)
    for bar, v in zip(gbars, gvals):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.02, f"{v:.3f}", ha="center", va="bottom", fontweight="bold", fontsize=10)
    ax.axvline(2.5, color="#9ca3af", ls="--", lw=1.0, zorder=2)
    ax.text(1.0, 0.92, "Nominal (no kick)", ha="center", fontsize=10, color=MUTED, fontweight="bold")
    ax.text(4.0, 0.92, "KickPulse (1.5 m/s^2, 0.8 s)", ha="center", fontsize=10, color=MUTED, fontweight="bold")
    ax.text(
        4.35, 0.80,
        "Live - Replay: +0.292 (p=1e-5)\nCounter-steer: 49.9% Native\nOnset delay: +4.09t | M26: 0/3",
        ha="center", va="top", fontsize=8.8,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#ffffff", edgecolor="#9ca3af", lw=0.8),
    )
    ax.set_xticks(xg)
    ax.set_xticklabels(groups, fontsize=9.5)
    ax.set_ylabel("Mean AlpaSim closed-loop score (n = 147)")
    ax.set_ylim(0, 1.02)
    ax.set_title("B. Sealed val-147: Visual Grounding & Recovery Gap")
    ax.grid(axis="y", color=GRID, ls=":", lw=0.8, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    fig.suptitle("Double-Frozen Vision Grafting on Sealed val-147 (n = 147, 10 Hz, 3 Seeds)", fontsize=13.5, fontweight="bold", y=0.98)
    fig.text(0.012, 0.012, "Source: github.com/cipher982/vision-graft-bench (commit 2682452). Markers in Panel A show seeds s7 (o), s42 (s), s1337 (^).", fontsize=9.0, color=MUTED)
    fig.tight_layout(rect=(0, 0.035, 1, 0.93))
    out = OUT_DIR / "val147-sealed-gap.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def make_dev60_cure_figure() -> pathlib.Path:
    """dev-60 (n=60, 10 Hz, 3 seeds): Zero-simulator Yaw-Twins cure, A1 attribution, and mechanism."""
    fig, axes = plt.subplots(1, 2, figsize=(13.2, 5.2), dpi=170)

    # Panel A: Nominal and KickPulse Live scores across Base, A1, A2, Native
    ax = axes[0]
    models = ["Base\n(3-seed)", "A1: Yaw-Twins\nData-Only", "A2: Yaw-Twins\n+ v2 & Diff", "Native\nSpringbok"]
    nom_vals = [0.5486, 0.5833, 0.5737, 0.7269]
    kick_vals = [0.2526, 0.3967, 0.4409, 0.6177]
    x = np.arange(len(models))
    w = 0.34
    b1 = ax.bar(x - w / 2, nom_vals, width=w, color=BLUE, edgecolor="#374151", lw=0.8, alpha=0.9, label="Nominal", zorder=3)
    b2 = ax.bar(x + w / 2, kick_vals, width=w, color=ROSE, edgecolor="#374151", lw=0.8, alpha=0.9, label="KickPulse Live", zorder=3)

    # Seed points (s7, s42, s1337)
    nom_seeds = [
        [0.5877, 0.5677, 0.4903],
        [0.6152, 0.5797, 0.5551],
        [0.5256, 0.6311, 0.5644],
    ]
    kick_seeds = [
        [0.2654, 0.2512, 0.2412],
        [0.3830, 0.4357, 0.3715],
        [0.4301, 0.4876, 0.4050],
    ]
    markers = ["o", "s", "^"]
    offsets = [-0.07, 0.0, 0.07]
    for i in range(3):
        for v, mk, dx in zip(nom_seeds[i], markers, offsets):
            ax.scatter([x[i] - w / 2 + dx], [v], color="#111827", marker=mk, s=22, zorder=5)
        for v, mk, dx in zip(kick_seeds[i], markers, offsets):
            ax.scatter([x[i] + w / 2 + dx], [v], color="#111827", marker=mk, s=22, zorder=5)

    nom_peaks = [max(nom_seeds[0]), max(nom_seeds[1]), max(nom_seeds[2]), nom_vals[3]]
    kick_peaks = [max(kick_seeds[0]), max(kick_seeds[1]), max(kick_seeds[2]), kick_vals[3]]
    for bar, v, pk in zip(b1, nom_vals, nom_peaks):
        ax.text(bar.get_x() + bar.get_width() / 2, max(v, pk) + 0.025, f"{v:.3f}", ha="center", va="bottom", fontweight="bold", fontsize=9.5, color="#1e3a8a")
    for bar, v, pk in zip(b2, kick_vals, kick_peaks):
        ax.text(bar.get_x() + bar.get_width() / 2, max(v, pk) + 0.025, f"{v:.3f}", ha="center", va="bottom", fontweight="bold", fontsize=9.5, color="#9f1239")

    ax.axhline(0.3886, color=TEAL, ls="--", lw=1.2, zorder=2, label="Sim-DAgger s42 (0.389)")
    ax.axhline(0.3401, color=SLATE, ls=":", lw=1.4, zorder=2, label="B1 Sim-Paired s7 (0.340)")
    ax.text(
        3.46, 0.99,
        "A2 vs Base: +0.188 (p=1.5e-4; no-s7: +0.200)\nA1 vs Base: +0.144 (p=4.7e-4, ~77% of gain)\nA2 vs A1: +0.044 (3/3 seeds, p=0.101)",
        ha="right", va="top", fontsize=8.0,
        bbox=dict(boxstyle="round,pad=0.35", facecolor="#fffbeb", edgecolor="#b45309", lw=0.9),
    )
    ax.set_xticks(x)
    ax.set_xticklabels(models, fontsize=9.8)
    ax.set_ylabel("Closed-loop AlpaSim score (dev-60, n = 60)")
    ax.set_ylim(0, 1.03)
    ax.set_title("A. Yaw-Twins Recovery & A1 Attribution (dev-60)")
    ax.grid(axis="y", color=GRID, ls=":", lw=0.8, zorder=0)
    ax.legend(loc="upper left", frameon=True, facecolor=BG, fontsize=8.0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    # Panel B: Mechanistic link (offline cos(dz, g) vs closed-loop onset lag)
    ax = axes[1]
    ax2 = ax.twinx()
    m3 = ["Base\n(3-seed)", "A1\n(Data-Only)", "A2\n(+ v2 & Diff)"]
    cos_vals = [-0.0004, 0.0215, 0.0383]
    lat_vals = [4.87, 2.46, 1.46]
    x3 = np.arange(len(m3))
    wb = 0.34
    bc = ax.bar(x3 - wb / 2, cos_vals, width=wb, color=TEAL, edgecolor="#374151", lw=0.8, alpha=0.9, label="Offline early cos(dz, g)", zorder=3)
    bl = ax2.bar(x3 + wb / 2, lat_vals, width=wb, color=ORANGE, edgecolor="#374151", lw=0.8, alpha=0.85, label="Closed-loop onset delay (ticks)", zorder=3)

    ax.axhline(0.024, color=TEAL, ls="--", lw=1.2, label="Native offline cos(dz, g) (~0.024)")
    ax2.axhline(2.0, color="#b45309", ls=":", lw=1.4, label="Target <= +2.0 ticks (A1: 0/3, A2: 3/3)")
    for bar, v in zip(bc, cos_vals):
        y = v + 0.002 if v >= 0 else 0.002
        ax.text(bar.get_x() + bar.get_width() / 2, y, f"{v:+.4f}", ha="center", va="bottom", fontweight="bold", fontsize=9.8, color="#065f46")
    for bar, v in zip(bl, lat_vals):
        ax2.text(bar.get_x() + bar.get_width() / 2, v + 0.18, f"+{v:.2f}t", ha="center", va="bottom", fontweight="bold", fontsize=9.8, color="#9a3412")

    ax.set_xticks(x3)
    ax.set_xticklabels(m3, fontsize=10)
    ax.set_ylabel("Offline early Jacobian alignment cos(dz, g)", color="#065f46")
    ax2.set_ylabel("Closed-loop censored onset delay vs Native (10 Hz ticks)", color="#9a3412")
    ax.set_ylim(-0.006, 0.062)
    ax2.set_ylim(0, 7.2)
    ax.set_title("B. Readout Alignment Cuts Reaction Lag")
    ax.grid(axis="y", color=GRID, ls=":", lw=0.8, zorder=0)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper right", frameon=True, facecolor=BG, fontsize=8.4)
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)

    fig.suptitle("Pure-Yaw Real-Video Recovery Training on dev-60 (Development Split; vault-147 Unopened)", fontsize=13.0, fontweight="bold", y=0.98)
    fig.text(0.012, 0.012, "Source: github.com/cipher982/vision-graft-bench (commit 2682452). Strict M26 coupled proof: Base 0/3 -> A2 3/3. Ratio drop: +34.6 pp -> +7.5 pp.", fontsize=9.0, color=MUTED)
    fig.tight_layout(rect=(0, 0.035, 1, 0.93))
    out = OUT_DIR / "dev60-zero-sim-cure.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def _sign_for_scene(scene_id: str) -> float:
    h = int(hashlib.sha256(scene_id.encode("utf-8")).hexdigest()[:8], 16)
    return 1.0 if (h % 2 == 0) else -1.0


def _signed_lat_error_vs_nom(poses_k: np.ndarray, poses_nom: np.ndarray, kick_sign: float) -> np.ndarray:
    n = min(len(poses_k), len(poses_nom))
    pk = poses_k[:n]
    pn = poses_nom[:n]
    dx = pk[:, 0] - pn[:, 0]
    dy = pk[:, 1] - pn[:, 1]
    yaw = pn[:, 2]
    lat_left = -np.sin(yaw) * dx + np.cos(yaw) * dy
    return lat_left * kick_sign


def make_telemetry_figure() -> pathlib.Path:
    """3-scene synchronized 10 Hz recovery telemetry regenerated from fig7_dev60_3scene_telemetry.json."""
    tel = load_json("results/fig7_dev60_3scene_telemetry.json")
    arms = tel["arms"]
    scenes = [
        ("clipgt-c6c01d25-ff8a-4cc3-9d33-27598d48dd90", "Scene 1 (dev-60): Hard-Turn Residual Lag"),
        ("clipgt-96eb4700-3f26-4629-86df-7e736935f51d", "Scene 2 (dev-60): In-Window Recovery (0.6 s)"),
        ("clipgt-a95fd3b2-ae3e-4c4a-8e24-f543bb0e3db0", "Scene 3 (dev-60): Live vs Blind Replay"),
    ]
    styles = [
        ("kick_A2_s7", "nom_A2_s7", "A2 Yaw-Twins + Diff (s7)", TEAL, "-", 2.3),
        ("kick_A1_s7", "nom_A1_s7", "A1 Yaw-Twins Only (s7)", BLUE, "-.", 1.9),
        ("kick_B1_s7", "nom_B1_s7", "B1 Sim-Paired Ref (s7)", SLATE, "--", 1.7),
        ("kick_A2_s7_replay", "nom_A2_s7", "A2 Blind Replay (s7)", GRAY, ":", 1.9),
    ]

    fig, axes = plt.subplots(2, 3, figsize=(13.6, 6.8), dpi=170)
    for col, (sid, title) in enumerate(scenes):
        ksign = _sign_for_scene(sid)
        ax_s = axes[0, col]
        ax_e = axes[1, col]

        ax_s.axvspan(0.0, 0.8, color="#fed7aa", alpha=0.50, zorder=0, label="Kick window (0-0.8 s)" if col == 0 else None)
        ax_s.axhline(0.0, color="#6b7280", ls=":", lw=0.9)
        ax_s.axhline(0.25, color="#b45309", ls="--", lw=0.9, alpha=0.75, label="M26 threshold (0.25 m/s^2)" if col == 0 else None)
        ax_e.axvspan(0.0, 0.8, color="#fed7aa", alpha=0.50, zorder=0)
        ax_e.axhline(0.0, color="#6b7280", ls=":", lw=0.9)

        for k_arm, n_arm, lbl, color, ls, lw in styles:
            kd = arms[k_arm][sid]
            nd = arms[n_arm][sid]
            pk = np.asarray(kd["ego_pose_xyyaw"], dtype=np.float64)
            pn = np.asarray(nd["ego_pose_xyyaw"], dtype=np.float64)
            ak = np.asarray(kd["policy_lat_accel"], dtype=np.float64)
            an = np.asarray(nd["policy_lat_accel"], dtype=np.float64)
            n = min(len(pk), len(pn), len(ak), len(an))
            end_i = min(n, 76)
            sl = slice(20, end_i)
            t_rel = (np.arange(n) - 30) * 0.1
            s_err = _signed_lat_error_vs_nom(pk, pn, ksign)
            dlat_a = (ak[:n] - an[:n]) * (-ksign)
            ax_s.plot(t_rel[sl], dlat_a[sl], color=color, ls=ls, lw=lw, label=lbl if col == 2 else None)
            ax_e.plot(t_rel[sl], s_err[sl], color=color, ls=ls, lw=lw)

        ax_s.set_title(title, fontsize=10.5)
        ax_s.set_xlim(-1.0, 4.5)
        ax_e.set_xlim(-1.0, 4.5)
        ax_e.set_xlabel("Time from kick onset (s)")
        if col == 0:
            ax_s.set_ylabel("Signed counter-steering (m/s^2)")
            ax_e.set_ylabel("Time-sync cross-track offset (m)")
            ax_s.legend(loc="upper left", frameon=True, facecolor=BG, fontsize=8.3)
        if col == 2:
            ax_s.legend(loc="upper right", frameon=True, facecolor=BG, fontsize=8.3)
        for ax_t in (ax_s, ax_e):
            ax_t.grid(True, color=GRID, ls=":", lw=0.7)
            for side in ("top", "right"):
                ax_t.spines[side].set_visible(False)

    fig.suptitle("Synchronized 10 Hz Closed-Loop Telemetry on 3 Declared dev-60 Scenes (Zero Raw Frames)", fontsize=13.0, fontweight="bold", y=0.98)
    fig.text(0.012, 0.012, "Source: github.com/cipher982/vision-graft-bench (commit 2682452, results/fig7_dev60_3scene_telemetry.json). Row 2 plots time-synchronized offset.", fontsize=9.0, color=MUTED)
    fig.tight_layout(rect=(0, 0.035, 1, 0.93))
    out = OUT_DIR / "dev60-3scene-telemetry.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def main() -> None:
    apply_style()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for fn in (make_val147_figure, make_dev60_cure_figure, make_telemetry_figure):
        p = fn()
        print(f"wrote {p}")


if __name__ == "__main__":
    main()
