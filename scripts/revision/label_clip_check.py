"""Exploratory: what changes if memory RUL labels are clipped at 125 before taking neighbor variance.

The evaluation scripts use unclipped labels; scripts/populate_amkb.py stores clipped ones. Only the
neighbor labels change: models, neighbors, test RUL and the tuned rule are the same in both runs.
The unclipped run must reproduce the committed results, or the script stops.

usage: python scripts/revision/label_clip_check.py FD001_CHECKPOINT_DIR   (holds best_model_seed42..46.pt)
Needs the FD002-FD004 checkpoints from engine_cap_fd234.py. Writes data/revision_label_clip.json.
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

import numpy as np
import torch
from scipy.stats import spearmanr

from _env import ROOT
import decision_grounding_reanalysis as r
import engine_cap_fd234 as e
from engine_cap_check import one_per_engine

SUBSETS = ("FD001", "FD002", "FD003", "FD004")
LABELS = ("unclipped", "clipped")
ARMS = ("unrestricted", "capped")


def committed_cost(subset, seed, arm):
    """Cost already on record for unclipped labels (None where nothing is committed)."""
    if subset == "FD001":
        if arm == "capped":
            return None
        old = json.loads((ROOT / "data" / "revision_r1_r3_r4.json").read_text())
        return old[f"seed{seed}"]["decision"]["paper_cost_model"]["breakdown"]["atlas"]["total"]
    old = json.loads(e.OUT.read_text())
    return old[subset]["seeds"][f"seed{seed}"]["paper_cost_model"][arm]["cost"]


def main():
    fd001 = Path(sys.argv[1])
    logging.disable(logging.INFO)
    torch.set_num_threads(e.THREADS)
    p, out = r.params(), {"cap": r.CAP, "cost_model": "paper_cost_model"}
    for subset in SUBSETS:
        data = r.load_data() if subset == "FD001" else r.load_data(subset, e.PerConditionAdapter)
        Xte, yte, Xtr, ytr, utr, train_ids = data
        memory = {"unclipped": ytr, "clipped": np.minimum(ytr, r.CAP)}
        per_engine = {a: {lb: [] for lb in LABELS} for a in ARMS}
        share = float(np.mean(ytr > r.CAP))
        seeds = {}
        for seed in e.SEEDS:
            ck = fd001 / f"best_model_seed{seed}.pt" if subset == "FD001" else e.checkpoint(subset, seed)
            zte, pte, ztr, ptr = r.encode(ck, Xte, Xtr)
            dist = r.cdist(zte, ztr, metric="cosine")
            order = np.argsort(dist, axis=1)
            val = r.validation_mask(utr, train_ids, seed)
            tuned = r.threshold_policy(pte, *r.tune_thresholds(ptr[val], ytr[val], p))
            idx = {"unrestricted": order[:, :r.K],
                   "capped": np.array([one_per_engine(row, utr) for row in order])}
            block = {"tuned_cost": r.total(tuned, yte, p)}
            for arm in ARMS:
                nd = np.take_along_axis(dist, idx[arm], axis=1)
                for lb in LABELS:
                    ny = memory[lb][idx[arm]]
                    var = np.var(ny, axis=1)
                    acts = r.atlas_policy(pte, var, p)
                    cost = r.total(acts, yte, p)
                    # the committed FD001 results are the paper's, which now use clipped labels
                    if lb == ("clipped" if subset == "FD001" else "unclipped"):
                        ref = committed_cost(subset, seed, arm)
                        assert ref is None or abs(ref - cost) < 1e-6, (subset, seed, arm, ref, cost)
                    per_engine[arm][lb].append(np.array([float(r.cost(y, a, p)) for y, a in zip(yte, acts)]))
                    block.setdefault(arm, {})[lb] = {
                        "cost": cost,
                        "lead_time_failures": int(sum(yte[i] <= p["tau"][a] for i, a in enumerate(acts))),
                        "saving_vs_tuned_ci95_pct": r.paired_bootstrap(tuned, acts, yte, p),
                        "median_sigma": float(np.median(np.sqrt(var))),
                        "confidence_raw_mean": float(r.confidence(nd, ny, False).mean()),
                        "confidence_raw_spearman": r.boot_spearman(r.confidence(nd, ny, False), np.abs(pte - yte)),
                        "mc_interval_coverage": r.coverage(pte, var, yte),
                        # error on the model's own scale: it cannot predict above the cap
                        "confidence_spearman_vs_clipped_error": float(spearmanr(
                            r.confidence(nd, ny, False), np.abs(pte - np.minimum(yte, r.CAP))).correlation),
                        "maintenance_on_rul_over_30": int(sum(
                            a != r.A.CONTINUE_OPERATION and y > 30 for y, a in zip(yte, acts))),
                    }
            seeds[f"seed{seed}"] = block
            print(subset, seed, "done", flush=True)

        pooled = {}
        mean = {a: {lb: np.mean(per_engine[a][lb], axis=0) for lb in LABELS} for a in ARMS}
        fails = {a: {lb: sum(s[a][lb]["lead_time_failures"] for s in seeds.values()) for lb in LABELS} for a in ARMS}
        for arm in ARMS:
            point, ci = e.pooled_saving(mean[arm]["unclipped"], mean[arm]["clipped"])
            pooled[arm] = {"mean_cost": {lb: float(mean[arm][lb].sum()) for lb in LABELS},
                           "lead_time_failures_all_seeds": fails[arm],
                           "clipped_saving_vs_unclipped_pct": point, "ci95_pct": ci}
        # the engine-cap comparison redone with clipped labels
        point, ci = e.pooled_saving(mean["unrestricted"]["clipped"], mean["capped"]["clipped"])
        cost_word, fail_word, name = e.verdict(ci, fails["unrestricted"]["clipped"], fails["capped"]["clipped"])
        pooled["cap_with_clipped_labels"] = {"capped_saving_vs_unrestricted_pct": point, "ci95_pct": ci,
                                             "cost": cost_word, "failures": fail_word, "verdict": name}
        out[subset] = {"share_memory_labels_over_cap": share, "seeds": seeds, "pooled": pooled}

    path = ROOT / "data" / "revision_label_clip.json"
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    main()
