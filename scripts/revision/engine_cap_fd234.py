"""Pre-specified test of the one-window-per-engine limit on FD002-FD004 (see engine_cap_protocol.md).

Trains data/models/fd00x_seed{42..46}.pt if missing, then writes data/revision_engine_cap_fd234.json.
usage: python scripts/revision/engine_cap_fd234.py [--workers N] [--check]
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

import numpy as np
import torch

from _env import ROOT
import decision_grounding_reanalysis as r
from engine_cap_check import one_per_engine
from server.adapters.cmapss_adapter import CMAPSSAdapter, INFORMATIVE_SENSORS
from server.atlas import train_rul, world_model

SUBSETS = {"FD002": 6, "FD003": 1, "FD004": 6}  # subset -> operating conditions
SEEDS = range(42, 47)
THREADS = 3  # fixed so that a rerun gives the same weights whatever --workers is
OUT = ROOT / "data" / "revision_engine_cap_fd234.json"


class PerConditionAdapter(CMAPSSAdapter):
    """CMAPSSAdapter with min-max fit per operating condition (op_set_1 rounded) on the training engines."""

    def _connect(self):
        super()._connect()
        cols = [4 + int(s[1:]) for s in INFORMATIVE_SENSORS]  # column of sensor s_j is 4 + j
        train = np.loadtxt(self._data_dir / f"train_{self.subset}.txt")
        cond = np.round(train[:, 2])
        self.stats = {c: (train[cond == c][:, cols].min(0), train[cond == c][:, cols].max(0))
                      for c in np.unique(cond)}
        for u in self._units.values():
            row_cond = np.round(u._raw[:, 2])
            lo = np.stack([self.stats[c][0] for c in row_cond])
            span = np.stack([self.stats[c][1] for c in row_cond]) - lo
            u._raw = u._raw.copy()
            u._raw[:, cols] = (u._raw[:, cols] - lo) / np.where(span == 0, 1.0, span)
            u._feature_min, u._feature_max = np.zeros(len(cols)), np.ones(len(cols))


def checkpoint(subset, seed):
    return r.MODELS / f"{subset.lower()}_seed{seed}.pt"


def train_one(subset, seed):
    dst = checkpoint(subset, seed)
    torch.set_num_threads(THREADS)
    logging.disable(logging.INFO)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # train() writes to fixed FD001 file names; send all of them to a throwaway directory
        train_rul.MODELS_DIR = world_model.MODELS_DIR = train_rul._PROJECT_ROOT = tmp
        train_rul.CMAPSSAdapter = PerConditionAdapter
        train_rul.train(subset=subset, seed=seed, epochs=50, batch_size=256, lr=1e-3,
                        seq_len=30, hidden_size=64, num_layers=2, dropout=0.2)
        shutil.copy(tmp / "best_model.pt", dst.with_suffix(".tmp"))
    os.replace(dst.with_suffix(".tmp"), dst)
    return dst.name


def pooled_saving(cost_unrestricted, cost_capped, n=2000, seed=0):
    """Bootstrap over engines of 100*(unrestricted - capped)/unrestricted; inputs are per engine."""
    idx = np.random.default_rng(seed).integers(0, len(cost_capped), (n, len(cost_capped)))
    pct = 100 * (cost_unrestricted[idx].sum(1) - cost_capped[idx].sum(1)) / cost_unrestricted[idx].sum(1)
    point = 100 * (cost_unrestricted.sum() - cost_capped.sum()) / cost_unrestricted.sum()
    return float(point), [float(np.percentile(pct, 2.5)), float(np.percentile(pct, 97.5))]


def verdict(ci, fail_unrestricted, fail_capped):
    """Protocol rule. Returns (cost, failures, verdict)."""
    cost = 1 if ci[0] > 0 else -1 if ci[1] < 0 else 0
    fail = int(np.sign(fail_unrestricted - fail_capped))
    signs = {cost, fail} - {0}
    name = {frozenset(): "no effect", frozenset({1}): "helps", frozenset({-1}): "hurts",
            frozenset({1, -1}): "trade-off"}[frozenset(signs)]
    words = {1: "better", 0: "no clear difference", -1: "worse"}
    return words[cost], {1: "better", 0: "same", -1: "worse"}[fail], name


def overall(verdicts):
    ok = verdicts.count("helps") >= 2 and not {"hurts", "trade-off"} & set(verdicts)
    return "supported" if ok else "not supported"


def self_check():
    assert verdict([1, 2], 3, 3)[2] == "helps" and verdict([-1, 1], 0, 0)[2] == "no effect"
    assert verdict([-2, -1], 3, 0)[2] == "trade-off" and verdict([-1, 1], 0, 1)[2] == "hurts"
    assert overall(["helps", "helps", "no effect"]) == "supported"
    assert overall(["helps", "helps", "trade-off"]) == "not supported"
    # with one operating condition the new normalization must equal the FD001 adapter
    for subset, n_cond in (("FD001", 1), ("FD003", 1), ("FD002", 6), ("FD004", 6)):
        a, b = (cls(subset=subset, split="test") for cls in (CMAPSSAdapter, PerConditionAdapter))
        a.connect(); b.connect()
        assert len(b.stats) == n_cond, (subset, len(b.stats))
        fa, fb = (np.array([x.feature_vector for x in ad.get_unit_history("unit_1")]) for ad in (a, b))
        assert np.allclose(fa, fb) == (n_cond == 1), subset


def evaluate_subset(subset):
    Xte, yte, Xtr, ytr, utr, train_ids = r.load_data(subset, PerConditionAdapter)
    models = {"paper_cost_model": r.params(), "with_discarded_life": r.params(c_life=50 / 125)}
    per_engine = {m: {"unrestricted": [], "capped": [], "tuned": []} for m in models}
    failures = {m: {"unrestricted": 0, "capped": 0, "tuned": 0} for m in models}
    seeds = {}
    for seed in SEEDS:
        zte, pte, ztr, ptr = r.encode(checkpoint(subset, seed), Xte, Xtr)
        order = np.argsort(r.cdist(zte, ztr, metric="cosine"), axis=1)
        capped = np.array([one_per_engine(row, utr) for row in order])
        assert all(len(set(utr[row])) == r.K for row in capped)
        arms = {"unrestricted": order[:, :r.K], "capped": capped}
        val = r.validation_mask(utr, train_ids, seed)
        block = {"rmse_last_window": float(np.sqrt(np.mean((pte - yte) ** 2))),
                 "queries_with_changed_neighbors": int(np.sum(np.any(arms["unrestricted"] != capped, axis=1)))}
        for m, p in models.items():
            thresholds = r.tune_thresholds(ptr[val], ytr[val], p)
            acts = {"tuned": r.threshold_policy(pte, *thresholds),
                    "fixed_rule": r.threshold_policy(pte, 30),
                    "cascade": r.threshold_policy(pte, 30, None, 60),
                    **{a: r.atlas_policy(pte, np.var(ytr[idx], axis=1), p) for a, idx in arms.items()}}
            res = {"tuned_thresholds_replace_now_soon": [int(t) for t in thresholds]}
            for name, a in acts.items():
                failed = [i for i, x in enumerate(a) if yte[i] <= p["tau"][x]]
                res[name] = {"cost": r.total(a, yte, p), "lead_time_failures": len(failed)}
                if name in arms:
                    idx = arms[name]
                    names = sorted(f"unit_{i + 1}" for i in range(len(yte)))  # load_data's query order
                    res[name]["failed_units"] = [names[i] for i in failed]
                    res[name]["engines_on_failed_units"] = [len(set(utr[idx[i]])) for i in failed]
                    res[name]["median_engines_per_query"] = float(np.median([len(set(utr[row])) for row in idx]))
                    # negative: this arm costs more than the tuned rule
                    res[name]["saving_vs_tuned_ci95_pct"] = r.paired_bootstrap(acts["tuned"], a, yte, p)
                if name in per_engine[m]:
                    per_engine[m][name].append(np.array([float(r.cost(y, x, p)) for y, x in zip(yte, a)]))
                    failures[m][name] += len(failed)
            # positive: capped is cheaper than unrestricted
            res["capped_saving_vs_unrestricted_ci95_pct"] = r.paired_bootstrap(acts["unrestricted"], acts["capped"], yte, p)
            block[m] = res
        seeds[f"seed{seed}"] = block
        print(subset, seed, "evaluated", flush=True)

    pooled = {}
    for m in models:
        mean = {a: np.mean(per_engine[m][a], axis=0) for a in per_engine[m]}
        point, ci = pooled_saving(mean["unrestricted"], mean["capped"])
        cost_word, fail_word, name = verdict(ci, failures[m]["unrestricted"], failures[m]["capped"])
        pooled[m] = {"mean_cost_over_seeds": {a: float(v.sum()) for a, v in mean.items()},
                     "lead_time_failures_all_seeds": failures[m],
                     "capped_saving_vs_unrestricted_pct": point, "ci95_pct": ci,
                     "cost": cost_word, "failures": fail_word, "verdict": name}
    return {"n_test_units": len(yte), "n_memory_windows": len(ytr), "seeds": seeds, "pooled": pooled}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--check", action="store_true", help="run the self-check only")
    args = ap.parse_args()
    logging.disable(logging.INFO)
    self_check()
    print("self-check ok", flush=True)
    if args.check:
        return
    todo = [(s, seed) for seed in SEEDS for s in SUBSETS if not checkpoint(s, seed).exists()]
    if todo:
        with ProcessPoolExecutor(args.workers) as pool:
            for done in as_completed([pool.submit(train_one, *t) for t in todo]):
                print("trained", done.result(), flush=True)
    torch.set_num_threads(THREADS)
    res = {"protocol": "scripts/revision/engine_cap_protocol.md", "k": r.K}
    for subset in SUBSETS:
        res[subset] = evaluate_subset(subset)
    res["overall"] = overall([res[s]["pooled"]["paper_cost_model"]["verdict"] for s in SUBSETS])
    OUT.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print("overall:", res["overall"], "->", OUT)


if __name__ == "__main__":
    main()
