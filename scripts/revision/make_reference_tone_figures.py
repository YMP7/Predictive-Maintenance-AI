"""Single-column Figures 1-3 of paper_reference_tone.md. Every number is computed here from the FD001 ablation checkpoint.

usage: python scripts/revision/make_reference_tone_figures.py
Writes docs/paper/ieee/fig_rt1.png (architecture), fig_rt3.png (one unit) and fig_rt4.png (test set).
"""
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import decision_grounding_reanalysis as base
import round2_reanalysis as r2
from _env import ROOT
from server.adapters.cmapss_adapter import CMAPSSAdapter

OUT = ROOT / "docs" / "paper" / "ieee"
BLUE, RED, GREEN, PURPLE, ORANGE, GREY = "#2f6db5", "#c4472d", "#2e8b57", "#6a51a3", "#d98a1f", "#666666"
ACT = {"CONTINUE_OPERATION": "continue", "SCHEDULE_MAINTENANCE_SOON": "schedule soon",
       "SCHEDULE_MAINTENANCE_NOW": "schedule now", "REPLACE_IMMEDIATELY": "replace now"}
W = 3.4  # one IEEE column, in inches, so the type prints at the size set here
plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans"], "font.size": 7,
                     "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300})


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
    # the same worked example the six-page paper tabulates
    ref = json.loads((ROOT / "data" / "revision_round2.json").read_text())["worked_example"]
    assert ex["unit_index"] == ref["unit_index"] and ex["recommendation"] == ref["recommendation"]
    assert np.isclose(ex["predicted_rul"], ref["predicted_rul"], atol=1e-3)
    assert np.isclose(ex["sigma"], ref["sigma"], atol=1e-3)
    return dict(ex=ex, pred=pte, true=yte, sd=sd, acts=acts, u=u, history=history)


# ---------------------------------------------------------------- output for one unit
def one_unit(d):
    ex, H = d["ex"], 2.02
    fig = plt.figure(figsize=(W, H))

    def inset(x, y, iw, ih):  # inches from the top left
        return fig.add_axes([x / W, 1 - (y + ih) / H, iw / W, ih / H])

    hist = d["history"]
    cyc = [r.cycle for r in hist]
    for i, a in enumerate(ex["attribution"]):
        name, key = a["sensor_name"].split("(")[1].split()[0], a["sensor_name"].split()[0]
        v = np.array([r.raw_features[key] for r in hist])
        p = inset(0.36 + i * 1.14, 0.17, 0.76, 0.56)
        p.plot(cyc, v, color=GREY, lw=0.4)
        p.plot(cyc, np.convolve(np.pad(v, (9, 0), mode="edge"), np.ones(10) / 10, mode="valid"), color=BLUE, lw=0.9)
        p.axvspan(cyc[-30], cyc[-1], color=ORANGE, alpha=0.15, lw=0)
        p.set_title(f"{name} ({key})", fontsize=7, pad=2)
        p.set_xlabel("cycle", labelpad=0); p.tick_params(labelsize=6, pad=1, length=2)

    labels = [n["rul"] for n in ex["neighbours"]]
    n = inset(0.3, 1.1, 1.75, 0.64)
    n.bar(range(1, 11), labels, color=PURPLE, width=0.65, label="cited RUL")
    n.axhline(ex["predicted_rul"], color=GREEN, lw=1, label=f"estimate {ex['predicted_rul']:.1f}")
    n.axhline(ex["true_rul"], color=RED, lw=1, ls="--", label=f"true {ex['true_rul']:.0f}")
    n.set_xticks(range(1, 11), [c["engine"].split("_")[1] for c in ex["neighbours"]])
    n.set_ylim(0, 58); n.set_xlabel("cited engine, nearest first", labelpad=0)
    n.set_ylabel("cycles", labelpad=1); n.tick_params(labelsize=5.5, pad=1, length=2)
    n.legend(frameon=False, fontsize=5.5, ncol=3, loc="upper center", handlelength=1.2, columnspacing=0.6)

    c = inset(2.72, 1.1, 0.62, 0.64)
    costs = [v["expected_cost"] for v in ex["actions"].values()]
    c.barh([ACT[a] for a in ex["actions"]], costs,
           color=[GREEN if a == ex["recommendation"] else GREY for a in ex["actions"]], height=0.6)
    c.invert_yaxis(); c.set_xlim(0, max(costs) * 1.45); c.set_xticks([])
    c.set_xlabel("expected cost", labelpad=2); c.tick_params(labelsize=6, pad=1, length=0)
    for i, v in enumerate(costs):
        c.text(v + 15, i, f"${v:g}", va="center", fontsize=6)
    save(fig, "fig_rt3.png")


# ---------------------------------------------------------------- output over the test set
def test_set(d):
    order = np.argsort(d["true"], kind="stable")
    true, pred, sd = d["true"][order], d["pred"][order], d["sd"][order]
    acts = [str(d["acts"][i]) for i in order]
    x = np.arange(1, len(true) + 1)
    fig, (a, b, c) = plt.subplots(3, 1, figsize=(W, 2.05), sharex=True, gridspec_kw={"height_ratios": [1.5, 1, 0.9]})
    a.errorbar(x, pred, yerr=sd, fmt="o", ms=1.3, lw=0.5, color=BLUE, ecolor="#9dbbe3", label="estimate ± sigma")
    a.plot(x, true, color=RED, lw=0.9, label="true RUL")
    a.set_ylabel("RUL"); a.legend(frameon=False, fontsize=6)
    b.bar(x - 0.2, np.abs(pred - true), width=0.4, color=GREY, label="abs. error")
    b.bar(x + 0.2, sd, width=0.4, color=PURPLE, label="spread (sigma)")
    b.set_ylim(0, 60); b.set_ylabel("cycles"); b.legend(frameon=False, ncol=2, fontsize=6, loc="upper left")
    level = {name: i for i, name in enumerate(ACT)}
    c.scatter(x, [level[v] for v in acts], c=[[GREEN, ORANGE, RED, RED][level[v]] for v in acts], s=3)
    c.set_yticks(range(4), list(ACT.values())); c.set_ylim(-0.6, 3.6); c.tick_params(axis="y", labelsize=5.5)
    c.set_xlabel("test units, ordered by true RUL", labelpad=1); c.set_xlim(0, len(x) + 1)
    for p in (a, b, c):
        p.tick_params(pad=1, length=2)
    fig.tight_layout(pad=0.2, h_pad=0.3)
    save(fig, "fig_rt4.png")


def architecture():
    """Fig. 1 at column width, with few words so that they stay readable in print."""
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(W, 2.2))
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, 100); ax.set_ylim(0, 66); ax.axis("off")

    def box(x, y, text, color=BLUE, w=26, h=15):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.3,rounding_size=2",
                                    fc=color + "18", ec=color, lw=1))
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=7.5, linespacing=1.3)

    def arrow(x1, y1, x2, y2, color="#333"):
        ax.annotate("", (x2, y2), (x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=color, lw=0.9, shrinkA=0, shrinkB=0))

    top, mid, low = 49, 26, 3
    box(1, top, "Machine\nreadings", GREY)
    box(35, top, "Adapter\n(normalize)")
    box(69, top, "LSTM with\nattention")
    box(69, mid, "Case memory\n(10 nearest)")
    box(35, mid, "Spread and\nattribution")
    box(1, mid, "Monte Carlo\nsimulation", ORANGE)
    box(1, low, "Ranked\nactions", ORANGE)
    box(35, low, "Human\napproval", RED)
    box(69, low, "Offline\nretraining", GREEN)
    arrow(27.5, top + 7.5, 34.5, top + 7.5)
    arrow(61.5, top + 7.5, 68.5, top + 7.5)
    arrow(82, top - .5, 82, mid + 15.5)
    arrow(68.5, mid + 7.5, 61.5, mid + 7.5)
    arrow(34.5, mid + 7.5, 27.5, mid + 7.5)
    arrow(14, mid - .5, 14, low + 15.5)
    arrow(27.5, low + 7.5, 34.5, low + 7.5)
    ax.plot([95.5, 98.5, 98.5], [low + 7.5, low + 7.5, top + 7.5], color=GREEN, lw=0.9)  # retrained model goes back
    arrow(98.5, top + 7.5, 95.5, top + 7.5, GREEN)
    save(fig, "fig_rt1.png")


if __name__ == "__main__":
    architecture()
    data = compute()
    one_unit(data)
    test_set(data)
    ex = data["ex"]
    print("unit", ex["unit_index"], "engines", len({n["engine"] for n in ex["neighbours"]}),
          "history", len(data["history"]), "actions", {str(a) for a in data["acts"]})
    print("wrote fig_rt1.png, fig_rt3.png, fig_rt4.png")
