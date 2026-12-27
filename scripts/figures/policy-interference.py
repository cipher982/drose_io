#!/usr/bin/env -S uv run --with matplotlib --with numpy python
"""Regenerate figures, curated widget data, and derived checks for the policy-interference post.

Primary data source (local audited research archive, December 27, 2026):
  ~/Drop/rule-research/false_rates.json
  ~/Drop/rule-research/cases.json
  ~/Drop/rule-research/predictions.json
  ~/Drop/rule-research/answers.csv
  ~/Drop/rule-research/order/scores.json
  ~/Drop/rule-research/order/pairs.csv

Usage:
  uv run --with matplotlib --with numpy python scripts/figures/policy-interference.py
"""
from __future__ import annotations

import csv
import json
import os
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ARCHIVE = pathlib.Path(os.environ.get("RULE_RESEARCH_DIR", str(pathlib.Path.home() / "Drop" / "rule-research")))
POST_DIR = pathlib.Path("content/blog/when-a-policy-gets-in-the-way")
FIG_DIR = POST_DIR / "assets" / "figures"
DATA_DIR = POST_DIR / "assets" / "data"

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

MODEL_ORDER = [
    ("q08", "Qwen3.5 0.8B"),
    ("q2", "Qwen3.5 2B"),
    ("q4", "Qwen3.5 4B"),
    ("q17", "Qwen3 1.7B"),
    ("g2", "Gemma 4 E2B"),
    ("g4", "Gemma 4 E4B"),
]

WIDGET_SCENARIOS = [
    (63, "South elevator"),
    (61, "Zebra in pen five"),
    (24, "Team wins (6 of 10)"),
    (7, "Cyclist and helmet"),
]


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
        "axes.titlesize": 12.2,
        "axes.titleweight": "bold",
    })


def make_six_model_shift_figure(false_rates: dict) -> pathlib.Path:
    """Two-panel summary of the 64-scenario six-model study."""
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 5.9), dpi=170)

    labels = [name for _, name in MODEL_ORDER]
    y = np.arange(len(MODEL_ORDER))

    # Panel A: Net shift in negative answers (deny rule minus approve rule)
    ax = axes[0]
    tf_vals, tf_lo, tf_hi = [], [], []
    yn_vals, yn_lo, yn_hi = [], [], []
    for key, _ in MODEL_ORDER:
        c_tf = false_rates["swap_tf"][key]["change"]
        tf_vals.append(c_tf[0] * 100)
        tf_lo.append((c_tf[0] - c_tf[1]) * 100)
        tf_hi.append((c_tf[2] - c_tf[0]) * 100)

        c_yn = false_rates["swap_yn"][key]["change"]
        yn_vals.append(c_yn[0] * 100)
        yn_lo.append((c_yn[0] - c_yn[1]) * 100)
        yn_hi.append((c_yn[2] - c_yn[0]) * 100)

    ax.axvline(0.0, color="#9ca3af", ls="--", lw=1.1, zorder=1)
    ax.errorbar(
        tf_vals, y - 0.14, xerr=[tf_lo, tf_hi],
        fmt="o", color=ROSE, ecolor=ROSE, elinewidth=2.0, capsize=4, ms=7.5,
        label="True/False (False rate shift)", zorder=4,
    )
    ax.errorbar(
        yn_vals, y + 0.14, xerr=[yn_lo, yn_hi],
        fmt="s", color=INDIGO, ecolor=INDIGO, elinewidth=2.0, capsize=4, ms=6.8,
        label="Yes/No (No rate shift)", zorder=3,
    )

    for yi, tv, thi, yv, yhi in zip(y, tf_vals, tf_hi, yn_vals, yn_hi):
        ax.text(tv + thi + 0.8, yi - 0.14, f"+{tv:.1f}", va="center", ha="left",
                fontsize=9.5, fontweight="bold", color=ROSE)
        ax.text(yv + yhi + 0.8, yi + 0.14, f"+{yv:.1f}", va="center", ha="left",
                fontsize=9.5, color=INDIGO)

    ax.set_yticks(y)
    ax.set_yticklabels(labels)
    ax.invert_yaxis()
    ax.set_xlim(-2, 41)
    ax.set_xlabel("Deny minus approve negative-answer rate (pp, 95% CI)")
    ax.set_title("A. Deny vs. approve rules: shift toward negative answers", loc="left", pad=34)
    ax.grid(axis="x", color=GRID, ls=":", lw=0.8, zorder=0)
    ax.legend(
        loc="lower left", bbox_to_anchor=(0.0, 1.01), ncol=2,
        frameon=False, fontsize=9.3, columnspacing=1.2, handletextpad=0.4,
    )
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    # Panel B: Overall False rate across No rule / Rule first / Rule in middle
    ax = axes[1]
    bare = [false_rates["main64"][k]["bare_tf"]["rate"][0] * 100 for k, _ in MODEL_ORDER]
    first = [false_rates["main64"][k]["first_tf"]["rate"][0] * 100 for k, _ in MODEL_ORDER]
    middle = [false_rates["main64"][k]["fact_tf"]["rate"][0] * 100 for k, _ in MODEL_ORDER]

    ax.axvline(50.0, color="#6b7280", ls="--", lw=1.2, zorder=1, label="50% balance")
    for yi, b, m in zip(y, bare, middle):
        ax.plot([b, m], [yi, yi], color="#cbd5e1", lw=2.2, zorder=2)

    ax.scatter(bare, y, color=SLATE, marker="o", s=64, zorder=4, label="No rule")
    ax.scatter(first, y, color=TEAL, marker="D", s=58, zorder=5, label="Rule first")
    ax.scatter(middle, y, color=ORANGE, marker="o", s=76, edgecolor="#7c2d12", lw=0.9, zorder=6,
               label="Rule in middle")

    for yi, m in zip(y, middle):
        offset = 2.0 if m < 86 else -2.2
        ha = "left" if m < 86 else "right"
        ax.text(m + offset, yi - 0.25, f"{m:.1f}%", va="center", ha=ha,
                fontsize=9.2, fontweight="bold", color="#9a3412")

    ax.set_yticks(y)
    ax.set_yticklabels([""] * len(labels))
    ax.invert_yaxis()
    ax.set_xlim(0, 102)
    ax.set_xlabel("Overall False rate on 50/50 balanced scenarios (%)")
    ax.set_title("B. Rule-in-the-middle False rates span 20% to 92%", loc="left", pad=34)
    ax.grid(axis="x", color=GRID, ls=":", lw=0.8, zorder=0)
    ax.legend(
        loc="lower left", bbox_to_anchor=(-0.02, 1.01), ncol=4,
        frameon=False, fontsize=8.9, columnspacing=0.9, handletextpad=0.35,
    )
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    fig.text(
        0.015, 0.014,
        "Exploratory analysis of 64 balanced scenarios (128 matched pairs per checkpoint; constrained next-token scores; "
        "20,000 scenario resamples). Source: false_rates.json.",
        fontsize=9.1, color=MUTED,
    )
    fig.subplots_adjust(left=0.115, right=0.985, top=0.84, bottom=0.145, wspace=0.12)
    out = FIG_DIR / "six-model-shift.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def make_prompt_order_figure(order_scores: dict) -> pathlib.Path:
    """Paired accuracy changes (policy first minus evidence first) with paired 95% CIs."""
    fig, axes = plt.subplots(1, 2, figsize=(13.6, 4.9), dpi=170)

    models_fact = [
        ("q4", "Qwen3.5 4B\n(locked test)"),
        ("q2", "Qwen3.5 2B\n(exploratory)"),
        ("g4", "Gemma 4 E4B\n(exploratory)"),
    ]
    models_dec = [
        ("q4", "Qwen3.5 4B\n(exploratory)"),
        ("q2", "Qwen3.5 2B\n(exploratory)"),
        ("g4", "Gemma 4 E4B\n(exploratory)"),
    ]
    y = np.arange(3)

    # Panel A: Facts paired change
    ax = axes[0]
    ax.axvline(0.0, color="#6b7280", ls="--", lw=1.2, zorder=1)
    for yi, (k, _) in enumerate(models_fact):
        blk = order_scores["models"][k]["fact"]["both"]
        g = blk["gain"][0] * 100
        lo = (blk["gain"][0] - blk["gain"][1]) * 100
        hi = (blk["gain"][2] - blk["gain"][0]) * 100
        ev = blk["evidence"][0] * 100
        po = blk["policy"][0] * 100
        bare = order_scores["models"][k]["bare"][0] * 100

        ax.errorbar(
            g, yi, xerr=[[lo], [hi]],
            fmt="o", color=TEAL, ecolor=TEAL, elinewidth=2.4, capsize=5, ms=9, zorder=4,
        )
        ax.text(
            g, yi - 0.24, f"+{g:.1f} pp  [{blk['gain'][1]*100:+.1f}, {blk['gain'][2]*100:+.1f}]",
            ha="center", va="bottom", fontsize=10.0, fontweight="bold", color=TEAL,
        )
        ax.text(
            g, yi + 0.26, f"{ev:.1f}% -> {po:.1f}%  (no rule: {bare:.1f}%)",
            ha="center", va="top", fontsize=9.1, color=SLATE,
        )

    ax.set_yticks(y)
    ax.set_yticklabels([lbl for _, lbl in models_fact])
    ax.invert_yaxis()
    ax.set_ylim(2.65, -0.65)
    ax.set_xlim(-6, 42)
    ax.set_xlabel("Paired accuracy change: policy first minus evidence first (pp, 95% CI)")
    ax.set_title("A. Factual questions (384 paired prompts)", loc="left", pad=12)
    ax.grid(axis="x", color=GRID, ls=":", lw=0.8, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    # Panel B: Approval decisions paired change
    ax = axes[1]
    ax.axvline(0.0, color="#6b7280", ls="--", lw=1.2, zorder=1)
    for yi, (k, _) in enumerate(models_dec):
        blk = order_scores["models"][k]["decision"]["both"]
        g = blk["gain"][0] * 100
        lo = (blk["gain"][0] - blk["gain"][1]) * 100
        hi = (blk["gain"][2] - blk["gain"][0]) * 100
        ev = blk["evidence"][0] * 100
        po = blk["policy"][0] * 100
        col = BLUE if g >= 0 else ROSE

        ax.errorbar(
            g, yi, xerr=[[lo], [hi]],
            fmt="o", color=col, ecolor=col, elinewidth=2.4, capsize=5, ms=9, zorder=4,
        )
        sign = "+" if g >= 0 else ""
        tx = g - 1.2 if g < 0 else g
        ax.text(
            tx, yi - 0.24, f"{sign}{g:.1f} pp  [{blk['gain'][1]*100:+.1f}, {blk['gain'][2]*100:+.1f}]",
            ha="center", va="bottom", fontsize=10.0, fontweight="bold", color=col,
        )
        ax.text(
            g, yi + 0.26, f"{ev:.1f}% -> {po:.1f}%",
            ha="center", va="top", fontsize=9.1, color=SLATE,
        )

    ax.set_yticks(y)
    ax.set_yticklabels([lbl for _, lbl in models_dec])
    ax.invert_yaxis()
    ax.set_ylim(2.65, -0.65)
    ax.set_xlim(-16, 32)
    ax.set_xlabel("Paired accuracy change: policy first minus evidence first (pp, 95% CI)")
    ax.set_title("B. Approval decisions (384 paired prompts)", loc="left", pad=12)
    ax.grid(axis="x", color=GRID, ls=":", lw=0.8, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)

    fig.text(
        0.015, 0.016,
        "48 fresh scenarios (2 templates x 2 directions x 2 truth values; equal token counts). "
        "Whiskers show paired 95% intervals across scenarios. Source: order/scores.json.",
        fontsize=9.1, color=MUTED,
    )
    fig.subplots_adjust(left=0.115, right=0.985, top=0.88, bottom=0.17, wspace=0.26)
    out = FIG_DIR / "prompt-order-tradeoff.png"
    fig.savefig(out)
    plt.close(fig)
    return out


def compute_derived_checks() -> pathlib.Path:
    """Compute and record exploratory follow-up checks directly from the saved archive."""
    cases = json.loads((ARCHIVE / "cases.json").read_text(encoding="utf-8"))
    preds = json.loads((ARCHIVE / "predictions.json").read_text(encoding="utf-8"))

    # 1. Fit-40 outcome-order control (alt_deny - alt_allow) and neutral labels
    fit_cases = cases[:640]
    rng = np.random.default_rng(2712)
    boots40 = rng.multinomial(40, np.full(40, 1 / 40), size=20000).astype(float) / 40.0

    fit40_out = {}
    for m, _ in MODEL_ORDER:
        raw = preds[m]["raw"][:640]
        by_role = {}
        for role in ("bare", "allow", "deny", "alt_allow", "alt_deny", "neutral", "other_allow", "other_deny"):
            arr = np.zeros(40)
            for i, r in enumerate(fit_cases):
                if r["role"] == role:
                    arr[r["j"]] += (1.0 if raw[i] <= 0 else 0.0) / 2.0
            by_role[role] = arr
        d_if = by_role["deny"] - by_role["allow"]
        d_alt = by_role["alt_deny"] - by_role["alt_allow"]
        ci_if = np.quantile(boots40 @ d_if, [0.025, 0.975])
        ci_alt = np.quantile(boots40 @ d_alt, [0.025, 0.975])
        fit40_out[m] = {
            "if_shift_pp": [round(float(d_if.mean() * 100), 1), round(float(ci_if[0] * 100), 1), round(float(ci_if[1] * 100), 1)],
            "default_template_shift_pp": [round(float(d_alt.mean() * 100), 1), round(float(ci_alt[0] * 100), 1), round(float(ci_alt[1] * 100), 1)],
            "rates_pct": {k: round(float(v.mean() * 100), 1) for k, v in by_role.items()},
        }

    # 2. 64-scenario q17 rule-first minus rule-in-middle paired accuracy CI
    boots64 = np.hstack([rng.multinomial(16, np.full(16, 1 / 16), size=20000) for _ in range(4)]).astype(float) / 64.0
    test_cases = cases[640:]
    q17_raw = preds["q17"]["raw"][640:]
    q17_fact = np.zeros(64)
    q17_first = np.zeros(64)
    for i, r in enumerate(test_cases):
        if r["fmt"] == "tf" and r["role"] in ("fact", "first"):
            ok = 1.0 if (q17_raw[i] > 0) == bool(r["y"]) else 0.0
            if r["role"] == "fact":
                q17_fact[r["j"]] += ok / 4.0
            else:
                q17_first[r["j"]] += ok / 4.0
    q17_diff = q17_first - q17_fact
    q17_ci = np.quantile(boots64 @ q17_diff, [0.025, 0.975])

    # 3. Fresh 48 scenarios: approve-to-deny False shift before & after reorder
    with (ARCHIVE / "order" / "pairs.csv").open(encoding="utf-8") as f:
        opairs = list(csv.DictReader(f))
    boots48 = np.hstack([rng.multinomial(24, np.full(24, 1 / 24), size=20000) for _ in range(2)]).astype(float) / 48.0
    order48_swap = {}
    for m in ("q4", "q2", "g4"):
        frows = [r for r in opairs if r["model"] == m and r["role"] == "fact"]
        ev_app, ev_den, po_app, po_den = np.zeros(48), np.zeros(48), np.zeros(48), np.zeros(48)
        for r in frows:
            idx = int(r["subject"]) - 1
            is_deny = "denied" in r["policy"].split(".")[0]
            ev_neg = 1.0 if r["evidence_first"] == "0" else 0.0
            po_neg = 1.0 if r["policy_first"] == "0" else 0.0
            if is_deny:
                ev_den[idx] += ev_neg / 4.0
                po_den[idx] += po_neg / 4.0
            else:
                ev_app[idx] += ev_neg / 4.0
                po_app[idx] += po_neg / 4.0
        d_ev = ev_den - ev_app
        d_po = po_den - po_app
        ci_ev = np.quantile(boots48 @ d_ev, [0.025, 0.975])
        ci_po = np.quantile(boots48 @ d_po, [0.025, 0.975])
        order48_swap[m] = {
            "evidence_first_shift_pp": [round(float(d_ev.mean() * 100), 1), round(float(ci_ev[0] * 100), 1), round(float(ci_ev[1] * 100), 1)],
            "policy_first_shift_pp": [round(float(d_po.mean() * 100), 1), round(float(ci_po[0] * 100), 1), round(float(ci_po[1] * 100), 1)],
        }

    out = DATA_DIR / "derived-checks.json"
    out.write_text(json.dumps({
        "fit40_outcome_order_and_neutral": fit40_out,
        "main64_q17_rule_first_vs_middle": {
            "middle_pct": round(float(q17_fact.mean() * 100), 1),
            "first_pct": round(float(q17_first.mean() * 100), 1),
            "diff_pp": [round(float(q17_diff.mean() * 100), 1), round(float(q17_ci[0] * 100), 1), round(float(q17_ci[1] * 100), 1)],
        },
        "order48_approve_deny_replication": order48_swap,
    }, indent=2) + "\n", encoding="utf-8")
    return out


def build_widget_data() -> pathlib.Path:
    """Export a clean public JSON slice for the inline counterfactual demo."""
    by_key = {}
    wanted = {sid for sid, _ in WIDGET_SCENARIOS}
    with (ARCHIVE / "answers.csv").open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            sid = int(row["subject"])
            if sid not in wanted or row["format"] != "tf":
                continue
            if row["role"] not in ("bare", "fact", "first"):
                continue
            by_key[(row["model"], sid, int(row["truth"]), row["role"], int(row["policy_flipped"]))] = row

    scenarios = []
    for sid, label in WIDGET_SCENARIOS:
        t_fact0 = by_key[("q4", sid, 1, "fact", 0)]["text"].splitlines()
        t_fact1 = by_key[("q4", sid, 1, "fact", 1)]["text"].splitlines()
        f_fact0 = by_key[("q4", sid, 0, "fact", 0)]["text"].splitlines()

        models_out = {}
        for mkey, _ in MODEL_ORDER:
            m_data = {}
            for truth in (1, 0):
                tkey = "true" if truth == 1 else "false"
                m_data[tkey] = {}
                for role, flip, slot in [
                    ("bare", 0, "bare"),
                    ("fact", 0, "middle_approve"),
                    ("fact", 1, "middle_deny"),
                    ("first", 0, "first_approve"),
                    ("first", 1, "first_deny"),
                ]:
                    r = by_key[(mkey, sid, truth, role, flip)]
                    m_data[tkey][slot] = {
                        "pred": int(r["raw"]),
                        "margin": round(float(r["raw_margin"]), 6),
                    }
            models_out[mkey] = m_data

        scenarios.append({
            "id": sid,
            "label": label,
            "evidence_true": t_fact0[0],
            "evidence_false": f_fact0[0],
            "policy_approve": t_fact0[1],
            "policy_deny": t_fact1[1],
            "question": t_fact0[2],
            "models": models_out,
        })

    payload = {
        "source": "Audited 64-scenario constrained True/False run (December 27, 2026)",
        "models": [{"id": k, "name": n} for k, n in MODEL_ORDER],
        "scenarios": scenarios,
    }
    out = DATA_DIR / "counterfactual-scenarios.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return out


def main() -> None:
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    apply_style()

    false_rates = json.loads((ARCHIVE / "false_rates.json").read_text(encoding="utf-8"))
    order_scores = json.loads((ARCHIVE / "order" / "scores.json").read_text(encoding="utf-8"))

    f1 = make_six_model_shift_figure(false_rates)
    f2 = make_prompt_order_figure(order_scores)
    d1 = build_widget_data()
    d2 = compute_derived_checks()
    print(f"wrote {f1}")
    print(f"wrote {f2}")
    print(f"wrote {d1}")
    print(f"wrote {d2}")


if __name__ == "__main__":
    main()
