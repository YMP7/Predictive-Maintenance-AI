"""Checks asked for by the second review of the reference-tone paper (all exploratory, FD001).

sweep      the 30 cost settings on every training seed, not only the stored checkpoint
retrieval  neighbours in window-statistic space instead of the learned 32-d state
capped     RMSE against test RUL capped at 125
partial    Spearman of neighbour spread with error, predicted RUL held fixed
latency    the request path with k=10 (needs the pgvector database)

Usage:  python scripts/revision/round3_checks.py            -> data/revision_round3.json
        python scripts/revision/round3_checks.py latency    -> data/revision_latency_k10.json
"""
from __future__ import annotations

import json
import sys

import numpy as np
from scipy.stats import rankdata, spearmanr

from _env import ROOT
import decision_grounding_reanalysis as base
import round2_reanalysis as r2
from decision_grounding_reanalysis import CAP, K

SEEDS = range(42, 47)


def rmse(pred, y):
    return float(np.sqrt(np.mean((pred - y) ** 2)))


def partial_spearman(x, y, given):
    """Pearson correlation of the rank residuals of x and y after removing the ranks of `given`."""
    rz = rankdata(given)
    rx, ry = (r - np.polyval(np.polyfit(rz, r, 1), rz) for r in (rankdata(x), rankdata(y)))
    return float(np.corrcoef(rx, ry)[0, 1])


def partial_block(spread, err, pred, n=2000, seed=0):
    idx = np.random.default_rng(seed).integers(0, len(err), (n, len(err)))
    bs = [partial_spearman(spread[i], err[i], pred[i]) for i in idx]
    return {"rho": partial_spearman(spread, err, pred),
            "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}


def retrieval_block(dist, ytr, pred, y):
    """Decision graph and error statistics when the spread comes from the given neighbours."""
    ny = np.minimum(ytr[np.argsort(dist, axis=1)[:, :K]], CAP)
    var, err = np.var(ny, axis=1), np.abs(pred - y)
    acts = base.atlas_policy(pred, var, base.params())
    return acts, {"neighbour_mean_rmse": rmse(ny.mean(axis=1), y),
                  "median_sigma": float(np.median(np.sqrt(var))),
                  "rs_spread_error": float(spearmanr(-var, err).correlation),
                  **r2.summarise(acts, y)}


def self_check():
    z, a, b = (np.random.default_rng(i).normal(size=500) for i in range(3))
    a, b = z + a, z + b  # related only through z
    assert spearmanr(a, b).correlation > 0.3 and abs(partial_spearman(a, b, z)) < 0.15


def main():
    self_check()
    Xte, yte, Xtr, ytr, utr, train_ids = base.load_data()
    Fte, Ftr = r2.window_features(Xte), r2.window_features(Xtr)
    mu, sd = Ftr.mean(axis=0), Ftr.std(axis=0) + 1e-9
    d_stats = base.cdist((Fte - mu) / sd, (Ftr - mu) / sd, metric="cosine")

    res = {"seeds": {}}
    for seed in SEEDS:
        zte, pte, ztr, ptr = base.encode(base.MODELS / f"best_model_seed{seed}.pt", Xte, Xtr)
        val = base.validation_mask(utr, train_ids, seed)
        pval, yval = ptr[val], ytr[val]
        d_state = base.cdist(zte, ztr, metric="cosine")
        learned_acts, learned = retrieval_block(d_state, ytr, pte, yte)
        stats_acts, stats = retrieval_block(d_stats, ytr, pte, yte)
        _, ny = base.neighbors(zte, ztr, ytr)
        var, err = np.var(ny, axis=1), np.abs(pte - yte)
        sweep = r2.sweep_block(pte, var, pval, yval, yte)
        for row in sweep.pop("rows"):  # the sweep block has no fixed or cascade rule; count those too
            p = base.params(row["c_f"], row["tau"], row["c_life"])
            pols = base.policies(pte, var, pval, yval, p)[0]
            for name in ("fixed_rule", "cascade"):
                key = f"neighbour_cheaper_than_{name}"
                sweep[key] = sweep.get(key, 0) + (row["neighbour"] < base.total(pols[name], yte, p))
        res["seeds"][str(seed)] = {
            "rmse": rmse(pte, yte), "rmse_capped": rmse(pte, np.minimum(yte, CAP)),
            "sweep": sweep,
            "retrieval": {"learned_state": learned, "window_statistics": stats,
                          # positive = the learned-state spread is cheaper
                          "learned_vs_statistics_cost_ci95": base.paired_bootstrap(stats_acts, learned_acts, yte,
                                                                                   base.params())},
            "partial_spread_error_given_prediction": partial_block(np.sqrt(var), err, pte)}
        print(seed, "done", flush=True)
    out = ROOT / "data" / "revision_round3.json"
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)


def latency():
    """Re-run the paper's latency stages with every retrieval at k=10."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from benchmark_system import SystemBenchmarkRunner
    runner = SystemBenchmarkRunner()
    build = runner.ace.build_context
    runner.ace.build_context = lambda *a, **kw: build(*a, **{**kw, "k": K})
    res = {"k": K, "trials": runner.n_trials,
           "world_model_ms": runner.benchmark_stage_2_world_model()["cmapss"].to_dict(),
           "retrieval_ms": runner.benchmark_stage_3_amkb_retrieval()[f"k_{K}"].to_dict(),
           "attribution_ms": runner.benchmark_stage_5_explainability().to_dict(),
           "simulation_ms": runner.benchmark_stage_6_simulation().to_dict(),
           "end_to_end_ms": runner.benchmark_stage_8_end_to_end()["cmapss"].to_dict()}
    ctx = runner.ace.build_context("cmapss", "unit_1", 50, np.zeros((30, 14), np.float32))
    res["neighbours_returned"] = len(ctx.neighbors)
    out = ROOT / "data" / "revision_latency_k10.json"
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    latency() if sys.argv[1:] == ["latency"] else main()
