"""Figures 2-6 of paper_reference_tone.md. Every number is computed here from the FD001 ablation checkpoint.

usage: python scripts/revision/make_reference_tone_figures.py
Writes docs/paper/ieee/fig_rt2.png ... fig_rt6.png.
"""
import json
import textwrap

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

import decision_grounding_reanalysis as base
import round2_reanalysis as r2
from _env import ROOT
from server.adapters.cmapss_adapter import CMAPSSAdapter

OUT = ROOT / "docs" / "paper" / "ieee"
BLUE, RED, GREEN, PURPLE, ORANGE, GREY = "#2f6db5", "#c4472d", "#2e8b57", "#6a51a3", "#d98a1f", "#666666"
FILL = {BLUE: "#eaf1fb", RED: "#fdecea", GREEN: "#e8f5ee", PURPLE: "#f1eef9", ORANGE: "#fdf3e3", GREY: "#f4f4f4"}
ACT = {"CONTINUE_OPERATION": "continue", "SCHEDULE_MAINTENANCE_SOON": "schedule soon",
       "SCHEDULE_MAINTENANCE_NOW": "schedule now", "REPLACE_IMMEDIATELY": "replace now"}
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 7,
                     "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})


# ---------------------------------------------------------------- drawing helpers (units are inches)
def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)  # y grows downward
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, title, body="", color=BLUE, size=6.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.06",
                                fc=FILL[color], ec=color, lw=0.8))
    ax.text(x + w / 2, y + 0.05, title, ha="center", va="top", fontsize=size + 0.5, fontweight="bold", color=color)
    if body:
        lines = title.count("\n") + 1
        ax.text(x + w / 2, y + 0.07 + 0.13 * lines, body, ha="center", va="top", fontsize=size, linespacing=1.3)


def arrow(ax, p, q, color=GREY):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=7, lw=0.8, color=color,
                                 shrinkA=0, shrinkB=0))


def inset(fig, w, h, x, y, iw, ih):
    """Axes placed in the same inch coordinates as the boxes."""
    return fig.add_axes([x / w, 1 - (y + ih) / h, iw / w, ih / h])


def save(fig, name):
    fig.savefig(OUT / name)
    plt.close(fig)


# ---------------------------------------------------------------- real values
def compute():
    base.CHECKPOINTS["paper"] = (base.MODELS / "best_model.pt", 46)
    Xte, yte, Xtr, ytr, utr, _ = base.load_data()
    ex = r2.worked_example(Xte, yte, Xtr, ytr, utr)
    zte, pte, ztr, _ = base.encode(base.CHECKPOINTS["paper"][0], Xte, Xtr)
    _, ny = base.neighbors(zte, ztr, ytr)
    sd = np.sqrt(np.var(ny, axis=1))
    acts = base.atlas_policy(pte, sd ** 2, base.params())
    u = ex["unit_index"] - 1
    te = CMAPSSAdapter(subset="FD001", split="test")
    te.connect()
    history = te.get_unit_history(sorted(te.machine_ids)[u])
    # the same numbers Table V reports
    ref = json.loads((ROOT / "data" / "revision_round2.json").read_text())["worked_example"]
    assert ex["unit_index"] == ref["unit_index"] and ex["recommendation"] == ref["recommendation"]
    assert np.isclose(ex["predicted_rul"], ref["predicted_rul"], atol=1e-3)
    assert np.isclose(ex["sigma"], ref["sigma"], atol=1e-3)
    return dict(ex=ex, pred=pte, true=yte, sd=sd, acts=acts, u=u, history=history)


# ---------------------------------------------------------------- Fig. 2: explanation workflow
def fig2(d):
    ex, W, H = d["ex"], 7.1, 2.75
    fig, ax = canvas(W, H)
    box(ax, 0.02, 0.05, 1.45, 1.3, "Query window", f"test unit {ex['unit_index']}\n30 cycles x 14 sensors")
    s = inset(fig, W, H, 0.2, 0.68, 1.1, 0.52)
    last = d["history"][-30:]
    s.plot([r.raw_features["s2"] for r in last], color=BLUE, lw=0.8)
    s.set_xticks([]); s.set_yticks([]); s.set_title("T24", fontsize=6, pad=1)
    box(ax, 1.72, 0.05, 1.45, 1.3, "World model",
        f"2-layer LSTM\n+ additive attention\n\nstate z (32-d)\nRUL estimate\n{ex['predicted_rul']:.1f} cycles", GREEN)
    near = "\n".join(f"{n['engine'].replace('unit_', 'engine ')}, cycle {n['cycle']}: {n['rul']:.0f}"
                     for n in ex["neighbours"][:3])
    box(ax, 3.42, 0.05, 1.65, 1.3, "Memory retrieval (AMKB)",
        f"10 nearest of 20,631 by\ncosine distance\n\n{near}\n...", PURPLE)
    labels = [n["rul"] for n in ex["neighbours"]]
    box(ax, 5.32, 0.05, 1.76, 1.3, "Confidence score",
        f"labels {min(labels):.0f}-{max(labels):.0f} cycles\nmean {np.mean(labels):.1f}\n"
        f"spread sigma = {ex['sigma']:.1f}\n\nC = {ex['confidence']:.3f}\n"
        f"rank {ex['confidence_rank_from_top']} of {ex['n_units']}", ORANGE)
    for x0, x1 in ((1.47, 1.72), (3.17, 3.42), (5.07, 5.32)):
        arrow(ax, (x0, 0.7), (x1, 0.7))

    box(ax, 0.6, 1.6, 2.57, 1.1, "Occlusion attribution", "set one channel to 0, predict again", RED)
    b = inset(fig, W, H, 1.45, 1.98, 1.45, 0.66)
    b.set_facecolor("none")
    names = [a["sensor_name"].split("(")[1].split()[0] for a in ex["attribution"]]
    vals = [a["magnitude"] for a in ex["attribution"]]
    b.barh(names, vals, color=RED, height=0.6)
    b.invert_yaxis(); b.set_xlim(0, max(vals) * 1.25); b.set_xticks([]); b.spines["bottom"].set_visible(False)
    b.tick_params(labelsize=6, length=0)
    for i, v in enumerate(vals):
        b.text(v + 0.5, i, f"+{v:.1f}", va="center", fontsize=6)
    report = (f"Prediction is grounded in 10 historically similar engine trajectories with an average true RUL of "
              f"{np.mean(labels):.1f} cycles. {names[0]} readings are actively driving this prediction toward a "
              f"shorter RUL estimate.")
    box(ax, 3.42, 1.6, 3.66, 1.1, "Explanation report (template text)",
        "\n".join(textwrap.wrap(report, 70)) + "\n\nCites labeled cases only, never model predictions.", GREY)
    arrow(ax, (2.45, 1.35), (2.45, 1.6))
    arrow(ax, (4.25, 1.35), (4.25, 1.6))
    arrow(ax, (3.17, 2.15), (3.42, 2.15))
    save(fig, "fig_rt2.png")


# ---------------------------------------------------------------- Fig. 3: simulation and decision
def fig3(d):
    ex, W, H = d["ex"], 3.45, 3.9
    fig, ax = canvas(W, H)
    box(ax, 0.3, 0.03, 2.85, 0.36, "Inputs",
        f"estimate {ex['predicted_rul']:.1f} cycles, spread {ex['sigma']:.1f}", GREEN)
    box(ax, 0.3, 0.55, 2.85, 1.05, "Monte Carlo simulation", "1,000 samples, clipped to [0, 125]", BLUE)
    h = inset(fig, W, H, 0.62, 0.95, 2.2, 0.46)
    h.set_facecolor("none")
    samples = np.clip(np.random.default_rng(42).normal(ex["predicted_rul"], ex["sigma"], 1000), 0, 125)
    h.hist(samples, bins=30, color=BLUE)
    for tau in (30, 10):
        h.axvline(tau, color=RED, lw=0.7, ls="--")
    h.set_xlim(5, 45); h.set_yticks([]); h.spines["left"].set_visible(False)
    h.tick_params(labelsize=5.5, pad=1, length=2)
    box(ax, 0.3, 1.76, 2.85, 1.1, "Cost of each action", "", ORANGE)
    tau = {"CONTINUE_OPERATION": 30, "SCHEDULE_MAINTENANCE_SOON": 10, "SCHEDULE_MAINTENANCE_NOW": 3,
           "REPLACE_IMMEDIATELY": 0}
    rows = [("action", "lead", "E[cost]", "p(fail)")]
    rows += [(ACT[a], str(tau[a]), f"${v['expected_cost']:g}", f"{v['p_fail'] + 1e-9:.2f}") for a, v in ex["actions"].items()]
    for i, row in enumerate(rows):
        for x, text in zip((0.45, 1.75, 2.3, 2.9), row):
            ax.text(x, 1.98 + 0.165 * i, text, va="top", fontsize=6.5, ha="left" if x == 0.45 else "center",
                    fontweight="bold" if row[0] == ACT[ex["recommendation"]] or i == 0 else "normal")
    box(ax, 0.3, 3.02, 2.85, 0.36, "Decision graph", "lowest (expected cost, p(fail), cost spread, name)", PURPLE)
    box(ax, 0.3, 3.52, 2.85, 0.36, ACT[ex["recommendation"]].replace("schedule", "Schedule maintenance"),
        "a work order needs human approval", RED)
    for y0, y1 in ((0.39, 0.55), (1.6, 1.76), (2.86, 3.02), (3.38, 3.52)):
        arrow(ax, (1.72, y0), (1.72, y1))
    save(fig, "fig_rt3.png")


# ---------------------------------------------------------------- Fig. 4: learning engine and safety gate
def fig4():
    W, H = 3.45, 4.3
    fig, ax = canvas(W, H)
    ax.text(W / 2, 0.02, "Learning engine", ha="center", va="top", fontweight="bold", fontsize=7.5)
    y = 0.2
    for title, body, color in (("Retrain in seeded batches", "", BLUE), ("Score the candidate", "validation RMSE", BLUE),
                               ("Within 3% of the best ever promoted?", "", ORANGE)):
        h = 0.36 if body else 0.26
        box(ax, 0.3, y, 2.85, h, title, body, color)
        if color != ORANGE:
            arrow(ax, (1.72, y + h), (1.72, y + h + 0.13))
        y += h + 0.13
    arrow(ax, (0.95, y - 0.13), (0.95, y))
    arrow(ax, (2.5, y - 0.13), (2.5, y))
    box(ax, 0.3, y, 1.3, 0.36, "Yes", "promote", GREEN)
    box(ax, 1.85, y, 1.3, 0.36, "No", "reject", RED)
    y += 0.55
    ax.plot([0.05, W - 0.05], [y, y], color=GREY, lw=0.6, ls=":")
    ax.text(W / 2, y + 0.06, "Agent safety gate", ha="center", va="top", fontweight="bold", fontsize=7.5)
    y += 0.25
    steps = [("Live alert", "fault type of one machine", GREY),
             ("Language-model assistant", "may only call a structured tool", PURPLE),
             ("Tool check", "action allowed for this fault type?", ORANGE),
             ("Pending work order", "role-checked human approval", RED)]
    for i, (title, body, color) in enumerate(steps):
        box(ax, 0.3, y, 2.85, 0.36, title, body, color)
        if i < len(steps) - 1:
            arrow(ax, (1.72, y + 0.36), (1.72, y + 0.45))
        y += 0.45
    ax.text(W / 2, y + 0.02, "Promotions and work orders go to a hash-chained audit log.",
            ha="center", va="top", fontsize=6)
    save(fig, "fig_rt4.png")


# ---------------------------------------------------------------- Fig. 5: output for one unit
def fig5(d):
    ex, W, H = d["ex"], 7.1, 3.82
    fig, ax = canvas(W, H)
    hist = d["history"]
    cyc = [r.cycle for r in hist]
    names = [a["sensor_name"].split("(")[1].split()[0] for a in ex["attribution"]]
    keys = [a["sensor_name"].split()[0] for a in ex["attribution"]]
    change = []
    for i, (name, key) in enumerate(zip(names, keys)):
        v = np.array([r.raw_features[key] for r in hist])
        p = inset(fig, W, H, 0.5 + i * 2.33, 0.2, 1.75, 0.95)
        p.plot(cyc, v, color=GREY, lw=0.6)
        p.plot(cyc, np.convolve(np.pad(v, (9, 0), mode="edge"), np.ones(10) / 10, mode="valid"), color=BLUE, lw=1.1)
        p.axvspan(cyc[-30], cyc[-1], color=ORANGE, alpha=0.15, lw=0)
        p.set_title(f"{name} ({key}), unit {ex['unit_index']}", fontsize=7, pad=2)
        p.set_xlabel("cycle", labelpad=0); p.tick_params(labelsize=6, pad=1)
        change.append(v[-10:].mean() - v[:10].mean())

    labels = [n["rul"] for n in ex["neighbours"]]
    n = inset(fig, W, H, 0.5, 1.66, 3.3, 0.95)
    n.bar(range(1, 11), labels, color=PURPLE, width=0.65, label="RUL of retrieved case")
    n.axhline(ex["predicted_rul"], color=GREEN, lw=1, label=f"estimate {ex['predicted_rul']:.1f}")
    n.axhline(ex["true_rul"], color=RED, lw=1, ls="--", label=f"true {ex['true_rul']:.0f} (afterwards)")
    n.set_xticks(range(1, 11), [c["engine"].split("_")[1] for c in ex["neighbours"]])
    n.set_ylim(0, 55); n.set_xlabel("engine of retrieved case, nearest first", labelpad=0)
    n.set_ylabel("cycles", labelpad=1); n.tick_params(labelsize=6, pad=1)
    n.legend(frameon=False, fontsize=5.8, ncol=3, loc="upper center")
    c = inset(fig, W, H, 4.65, 1.66, 2.35, 0.95)
    costs = [v["expected_cost"] for v in ex["actions"].values()]
    colors = [GREEN if a == ex["recommendation"] else GREY for a in ex["actions"]]
    c.barh([ACT[a] for a in ex["actions"]], costs, color=colors, height=0.6)
    c.invert_yaxis(); c.set_xlim(0, max(costs) * 1.2); c.set_xlabel("expected cost ($)", labelpad=0)
    c.tick_params(labelsize=6, pad=1, length=2)
    for i, v in enumerate(costs):
        c.text(v + 8, i, f"${v:g}", va="center", fontsize=6)

    moved = ", ".join(f"{nm} {'rose' if ch > 0 else 'fell'}" for nm, ch in zip(names, change))
    engines = len({x["engine"] for x in ex["neighbours"]})
    panels = [
        ("OBSERVED PATTERN", BLUE,
         f"Over {len(hist)} recorded cycles {moved} (mean of the last 10 against the first 10). These three "
         f"channels move the estimate most when occluded."),
        ("SIGNIFICANCE", GREEN,
         f"10 labeled cases from {engines} engines give {min(labels):.0f} to {max(labels):.0f} cycles. "
         f"Scheduling soon costs \\${ex['actions']['SCHEDULE_MAINTENANCE_SOON']['expected_cost']:g} against "
         f"\\${ex['actions']['CONTINUE_OPERATION']['expected_cost']:g} for continuing."),
        ("RISK / LIMITATION", RED,
         f"The estimate exceeded the true RUL by {ex['predicted_rul'] - ex['true_rul']:.0f} cycles. The score "
         f"ranks units and is not a probability. Costs are illustrative."),
    ]
    for i, (title, color, text) in enumerate(panels):
        box(ax, 0.06 + i * 2.35, 3.05, 2.27, 0.74, title, "\n".join(textwrap.wrap(text, 46)), color, size=6.3)
    save(fig, "fig_rt5.png")


# ---------------------------------------------------------------- Fig. 6: output over the test set
def fig6(d):
    order = np.argsort(d["true"], kind="stable")
    true, pred, sd = d["true"][order], d["pred"][order], d["sd"][order]
    acts = [str(d["acts"][i]) for i in order]
    x = np.arange(1, len(true) + 1)
    fig, (a, b, c) = plt.subplots(3, 1, figsize=(7.1, 3.7), sharex=True, gridspec_kw={"height_ratios": [1.5, 1, 0.8]})
    a.errorbar(x, pred, yerr=sd, fmt="o", ms=2, lw=0.6, color=BLUE, ecolor="#9dbbe3", label="estimate ± sigma")
    a.plot(x, true, color=RED, lw=1, label="true RUL")
    a.set_ylabel("RUL (cycles)"); a.legend(frameon=False, ncol=2, fontsize=6.5)
    b.bar(x - 0.2, np.abs(pred - true), width=0.4, color=GREY, label="absolute error")
    b.bar(x + 0.2, sd, width=0.4, color=PURPLE, label="neighbor spread (sigma)")
    b.set_ylabel("cycles"); b.legend(frameon=False, ncol=2, fontsize=6.5)
    level = {name: i for i, name in enumerate(ACT)}
    c.scatter(x, [level[v] for v in acts], c=[[GREEN, ORANGE, RED, RED][level[v]] for v in acts], s=7)
    c.set_yticks(range(4), list(ACT.values())); c.set_ylim(-0.6, 3.6); c.tick_params(axis="y", labelsize=6)
    c.set_xlabel("100 FD001 test units, ordered by true RUL"); c.set_xlim(0, len(x) + 1)
    fig.tight_layout(pad=0.3, h_pad=0.4)
    save(fig, "fig_rt6.png")


if __name__ == "__main__":
    data = compute()
    fig2(data)
    fig3(data)
    fig4()
    fig5(data)
    fig6(data)
    ex = data["ex"]
    print("unit", ex["unit_index"], "engines", len({n["engine"] for n in ex["neighbours"]}),
          "history", len(data["history"]), "actions", {str(a) for a in data["acts"]})
    print("wrote fig_rt2.png ... fig_rt6.png")
