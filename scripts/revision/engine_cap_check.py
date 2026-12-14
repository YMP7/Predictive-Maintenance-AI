"""Decision graph with unrestricted retrieval vs at most one neighbor window per engine.

Writes data/revision_engine_cap.json. Needs best_model_seed42..46.pt (see train_seed_checkpoints.py).
usage: python scripts/revision/engine_cap_check.py [checkpoint_dir]
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(Path(__file__).parent)]
import decision_grounding_reanalysis as r  # noqa: E402


def one_per_engine(order_row, units):
    seen, keep = set(), []
    for j in order_row:
        if units[j] not in seen:
            seen.add(units[j])
            keep.append(j)
            if len(keep) == r.K:
                break
    return keep


def main():
    models = Path(sys.argv[1]) if len(sys.argv) > 1 else r.MODELS
    Xte, yte, Xtr, ytr, utr, train_ids = r.load_data()
    p, out = r.params(), {}
    for seed in range(42, 47):
        zte, pte, ztr, ptr = r.encode(models / f"best_model_seed{seed}.pt", Xte, Xtr)
        order = np.argsort(r.cdist(zte, ztr, metric="cosine"), axis=1)
        val = r.validation_mask(utr, train_ids, seed)
        tuned = r.threshold_policy(pte, *r.tune_thresholds(ptr[val], ytr[val], p))
        tuned_cost = r.total(tuned, yte, p)
        res = {"tuned_cost": tuned_cost}
        capped = np.array([one_per_engine(row, utr) for row in order])
        assert all(len(set(utr[row])) == r.K for row in capped)
        for name, idx in (("nearest_windows", order[:, :r.K]), ("one_per_engine", capped)):
            acts = r.atlas_policy(pte, np.var(np.minimum(ytr[idx], r.CAP), axis=1), p)
            cost = r.total(acts, yte, p)
            failed = [i for i, a in enumerate(acts) if yte[i] <= p["tau"][a]]
            res[name] = {
                "cost": cost,
                "cost_over_tuned_pct": 100 * (cost - tuned_cost) / tuned_cost,
                # percentile bootstrap of 100*(tuned - atlas)/tuned: negative means ATLAS costs more
                "saving_vs_tuned_ci95_pct": r.paired_bootstrap(tuned, acts, yte, p),
                "lead_time_failures": len(failed),
                "engines_on_failed_units": [len(set(utr[idx[i]])) for i in failed],
                "median_engines_per_query": float(np.median([len(set(utr[row])) for row in idx])),
            }
        out[f"seed{seed}"] = res
    path = ROOT / "data" / "revision_engine_cap.json"
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
