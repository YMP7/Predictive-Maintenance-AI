"""Round-2 revision analyses for the ATLAS IEEE paper.

sigma     decision graph with a constant sigma in place of the neighbour-label spread
floor     cost of a "never continue below 30 predicted cycles" rule
tail      predicted vs observed probability of failing inside the longest lead time
rs_diff   bootstrap CI of r_s(neighbour spread) - r_s(prediction only)
simple    ridge and gradient boosting on window statistics, same unit splits as the LSTM
attrib    deletion test with perturbations other than the one used to rank the sensors
example   one test unit shown end to end, chosen without using test outcomes

Usage:  python scripts/revision/round2_reanalysis.py
Output: data/revision_round2.json
"""
from __future__ import annotations

import itertools
import json
import sys
from types import SimpleNamespace

import numpy as np
import torch
from scipy.stats import spearmanr

from _env import ROOT
sys.path.insert(0, str(ROOT / "scripts"))

from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

import attribution_faithfulness as af
import decision_grounding_reanalysis as base
from decision_grounding_reanalysis import A, ACTIONS, CAP
from server.adapters.domain_profile import get_profile
from server.atlas.adaptive_context import AdaptiveContext, NeighborContext
from server.atlas.explain import ExplanationEngine
from server.atlas.world_model import MODELS_DIR, WorldModel

SIGMA_GRID = (5, 10, 15, 20, 25, 30, 40)
DRAWS = 20


def life_cost():
    return base.params(c_life=50 / 125)


def summarise(actions, y):
    """Actions, lead-time failures, discarded cycles and both cost totals for one policy."""
    bd = base.breakdown(actions, y, base.params())
    return {"actions": [bd[a]["n"] for a in ACTIONS],
            "failures": sum(bd[a]["lead_time_failures"] for a in ACTIONS),
            "discarded": sum(bd[a]["discarded_cycles"] for a in ACTIONS),
            "cost": bd["total"], "cost_with_life": base.total(actions, y, life_cost())}


def floor_policy(actions, pred, threshold=30):
    """Never leave a unit on 'continue' when its predicted RUL is below the threshold."""
    return [A.SCHEDULE_MAINTENANCE_SOON if a == A.CONTINUE_OPERATION and yh < threshold else a
            for a, yh in zip(actions, pred)]


def residual_sigma(pval, yval):
    return float(np.sqrt(np.mean((pval - np.minimum(yval, CAP)) ** 2)))


def sigma_block(pred, var, pval, yval, y):
    n = len(y)
    res, med = residual_sigma(pval, yval), float(np.median(np.sqrt(var)))
    variants = {"neighbour": var,
                # added after the other two rows showed where the neighbour spread fails (post hoc)
                "neighbour_min_residual": np.maximum(var, res ** 2),
                "const_residual": np.full(n, res ** 2),
                "const_median_spread": np.full(n, med ** 2)}
    out = {"sigma_residual": res, "sigma_median_spread": med, "policies": {}}
    acts = {}
    for name, v in variants.items():
        acts[name] = base.atlas_policy(pred, v, base.params())
        out["policies"][name] = summarise(acts[name], y)
        out["policies"][name + "_life_aware"] = summarise(base.atlas_policy(pred, v, life_cost()), y)
    out["grid"] = {str(s): summarise(base.atlas_policy(pred, np.full(n, float(s) ** 2), base.params()), y)
                   for s in SIGMA_GRID}
    for name in ("const_residual", "const_median_spread"):
        # positive = the neighbour-spread policy is cheaper than the constant one
        out[f"neighbour_vs_{name}_ci95"] = base.paired_bootstrap(acts[name], acts["neighbour"], y, base.params())
    return out


def sweep_block(pred, var, pval, yval, y):
    """The 30 cost settings: neighbour spread vs a constant sigma vs the tuned rule."""
    res = residual_sigma(pval, yval)
    rows = []
    for c_f, tau, c_life in itertools.product((250, 500, 1000, 2000, 4000), (15, 20, 30), (0.0, 0.4)):
        p = base.params(c_f, tau, c_life)
        pols = base.policies(pred, var, pval, yval, p)[0]
        const = base.atlas_policy(pred, np.full(len(y), res ** 2), p)
        rows.append({"c_f": c_f, "tau": tau, "c_life": c_life,
                     "neighbour": base.total(pols["atlas"], y, p), "const": base.total(const, y, p),
                     "tuned": base.total(pols["tuned_threshold"], y, p)})
    costly = [r for r in rows if r["c_f"] >= 2000 and r["tau"] >= 20]
    loss = [100 * (r["neighbour"] / r["tuned"] - 1) for r in costly]
    return {"rows": rows,
            "neighbour_cheaper_than_const": sum(r["neighbour"] < r["const"] for r in rows),
            "neighbour_equal_const": sum(r["neighbour"] == r["const"] for r in rows),
            "neighbour_cheaper_than_tuned": sum(r["neighbour"] < r["tuned"] for r in rows),
            "const_cheaper_than_tuned": sum(r["const"] < r["tuned"] for r in rows),
            "neighbour_vs_const_median_pct": float(np.median([100 * (r["neighbour"] / r["const"] - 1) for r in rows])),
            "costly_failure_loss_vs_tuned_pct_range": [min(loss), max(loss)], "costly_settings": len(costly)}


def tail_block(pred, var, y):
    """Gaussian P(y <= 30) as the decision graph samples it, against what happened."""
    rng = np.random.default_rng(42)
    pf = np.array([float(np.mean(np.clip(rng.normal(m, max(np.sqrt(v), 1e-3), 1000), 0, CAP) <= 30))
                   for m, v in zip(pred, var)])
    observed = y <= 30
    wide = np.sqrt(var) > np.median(np.sqrt(var))
    return {"mean_predicted": float(pf.mean()), "observed": float(observed.mean()),
            "wide_spread": {"n": int(wide.sum()), "predicted": float(pf[wide].mean()),
                            "observed": float(observed[wide].mean())},
            "narrow_spread": {"n": int((~wide).sum()), "predicted": float(pf[~wide].mean()),
                              "observed": float(observed[~wide].mean())},
            "units_over_30_cycles": {"n": int((~observed).sum()), "mean_predicted": float(pf[~observed].mean())}}


def rs_diff(pred, var, y, n=2000, seed=0):
    err = np.abs(pred - y)
    spread, proxy = -np.sqrt(var), -pred
    idx = np.random.default_rng(seed).integers(0, len(y), (n, len(y)))
    diff = [spearmanr(spread[i], err[i]).correlation - spearmanr(proxy[i], err[i]).correlation for i in idx]
    point = spearmanr(spread, err).correlation - spearmanr(proxy, err).correlation
    return {"diff": float(point), "ci95": [float(np.percentile(diff, 2.5)), float(np.percentile(diff, 97.5))]}


def window_features(X):
    """Mean, last value and linear slope of every sensor over the window."""
    t = np.arange(X.shape[1]) - (X.shape[1] - 1) / 2
    slope = np.einsum("t,ntd->nd", t, X) / (t ** 2).sum()
    return np.concatenate([X.mean(axis=1), X[:, -1], slope], axis=1)


def phm(pred, y):
    d = pred - y
    return float(np.sum(np.where(d < 0, np.exp(-d / 13) - 1, np.exp(d / 10) - 1)))


def simple_baselines(Xte, yte, Xtr, ytr, utr, train_ids):
    Fte, Ftr, target = window_features(Xte), window_features(Xtr), np.minimum(ytr, CAP)
    out = {}
    for name, make in (("ridge", lambda s: Ridge(alpha=1.0)),
                       ("gradient_boosting", lambda s: HistGradientBoostingRegressor(random_state=s))):
        rmse, score = [], []
        for seed in range(42, 47):
            fit = ~base.validation_mask(utr, train_ids, seed)
            pred = np.clip(make(seed).fit(Ftr[fit], target[fit]).predict(Fte), 0, CAP)
            rmse.append(float(np.sqrt(np.mean((pred - yte) ** 2))))
            score.append(phm(pred, yte))
        out[name] = {"rmse_mean": float(np.mean(rmse)), "rmse_std": float(np.std(rmse)),
                     "phm_mean": float(np.mean(score)), "phm_std": float(np.std(score))}
    return out


def independent_deletion(domain):
    """Occlusion still ranks the sensors; the test perturbs them with noise or with another unit's channel."""
    checkpoint = next(MODELS_DIR / f for f in get_profile(domain).checkpoints if (MODELS_DIR / f).exists())
    model = WorldModel.load(str(checkpoint))
    model.eval()
    windows = [np.asarray(w, dtype=np.float32) for w in af.domain_windows(domain)[1]]
    dim = windows[0].shape[1]
    stack = np.stack(windows)
    channel_std = stack.reshape(-1, dim).std(axis=0)
    engine, ace = ExplanationEngine(), SimpleNamespace(get_world_model=lambda d, n: model)
    rng = np.random.default_rng(42)

    def predict(batch):
        """WorldModel.predict (forward, then clamp) for many windows at once."""
        with torch.no_grad():
            out = model(torch.tensor(np.stack(list(batch)), dtype=torch.float32)).rul_pred
        return out.reshape(-1).clamp(0.0, model.config.max_rul).numpy()

    def noisy(w, cols, seed):
        for j in range(DRAWS):
            v = w.copy()
            v[:, cols] += np.random.default_rng(seed + j).normal(0.0, channel_std[cols], size=(w.shape[0], len(cols)))
            yield v

    def swapped(w, cols, donors):
        for d in donors:
            v = w.copy()
            v[:, cols] = stack[d][:, cols]
            yield v

    ks = [k for k in (2, 3, 5) if k < dim]
    res = {name: {k: [] for k in ks} for name in ("noise", "swap")}
    for i, w in enumerate(windows):
        y0 = predict([w])[0]
        ranking = [a["sensor_index"] for a in engine.calculate_feature_attribution(w, ace, y0, domain)[0]]
        others = np.delete(np.arange(len(windows)), i)
        for k in ks:
            sets = [list(ranking[:k])] + [list(rng.choice(dim, size=k, replace=False)) for _ in range(DRAWS)]
            donors, seed = rng.choice(others, size=DRAWS), int(rng.integers(1 << 31))
            for name in res:  # same donors / noise seed for the top set and every random set
                deltas = []
                for cols in sets:
                    batch = noisy(w, cols, seed) if name == "noise" else swapped(w, cols, donors)
                    deltas.append(float(np.mean(np.abs(predict(batch) - y0))))
                res[name][k].append((deltas[0], float(np.mean(deltas[1:]))))
    return {name: {f"k{k}": {"top_beats_random_pct": 100.0 * float(np.mean([t > r for t, r in v])),
                             "mean_top": float(np.mean([t for t, _ in v])),
                             "mean_random": float(np.mean([r for _, r in v])), "n": len(v)}
                   for k, v in by_k.items()} for name, by_k in res.items()}


def window_cycles(utr):
    """Cycle number of every memory window (its position inside its engine, from 1)."""
    seen, out = {}, []
    for u in utr:
        seen[u] = seen.get(u, 0) + 1
        out.append(seen[u])
    return out


def worked_example(Xte, yte, Xtr, ytr, utr):
    ckpt, _ = base.CHECKPOINTS["paper"]
    zte, pte, ztr, _ = base.encode(ckpt, Xte, Xtr)
    nd, ny = base.neighbors(zte, ztr, ytr)
    var = np.var(ny, axis=1)
    order = np.argsort(base.cdist(zte, ztr, metric="cosine"), axis=1)[:, :base.K]
    acts = base.atlas_policy(pte, var, base.params())
    conf = base.confidence(nd, ny, False)
    # Selection rule, set before looking at any outcome: median neighbour spread among units sent to maintenance.
    sent = [i for i, a in enumerate(acts) if a != A.CONTINUE_OPERATION]
    unit = sorted(sent, key=lambda i: var[i])[len(sent) // 2]
    cycles = window_cycles(utr)
    model = WorldModel.load(str(ckpt))
    model.eval()
    ctx = AdaptiveContext(domain="cmapss", machine_id=str(unit + 1), query_cycle=0, predicted_rul=float(pte[unit]),
                          neighbors=[NeighborContext(machine_id=utr[j].split("/")[1], cycle=cycles[j],
                                                     rul=float(min(ytr[j], CAP)), distance=float(d))
                                     for j, d in zip(order[unit], nd[unit])],
                          average_neighbor_rul=float(ny[unit].mean()), machine_dna=None)
    report = ExplanationEngine().explain(ctx, window=Xte[unit], ace=SimpleNamespace(get_world_model=lambda d, n: model))
    rng = np.random.default_rng(42)
    for i in range(unit + 1):  # replay the policy's random stream up to this unit
        s = np.clip(rng.normal(pte[i], max(np.sqrt(var[i]), 1e-3), base.M_SAMPLES), 0, CAP)
    p = base.params()
    return {"unit_index": unit + 1, "n_sent_to_maintenance": len(sent), "predicted_rul": float(pte[unit]),
            "true_rul": float(yte[unit]), "sigma": float(np.sqrt(var[unit])), "confidence": float(conf[unit]),
            "confidence_rank_from_top": int((conf > conf[unit]).sum()) + 1, "n_units": len(yte),
            "recommendation": str(acts[unit]),
            "actions": {str(a): {"expected_cost": float(base.cost(s, a, p).mean()),
                                 "p_fail": float(np.mean(s <= p["tau"][a]))} for a in ACTIONS},
            "neighbours": [{"engine": n.machine_id, "cycle": n.cycle, "rul": n.rul, "distance": n.distance}
                           for n in ctx.neighbors],
            "attribution": report.sensor_attributions[:3], "justification": report.primary_justification}


def main():
    Xte, yte, Xtr, ytr, utr, train_ids = base.load_data()
    res = {"checkpoints": {}}
    for name, (ckpt, seed) in base.CHECKPOINTS.items():
        zte, pte, ztr, ptr = base.encode(ckpt, Xte, Xtr)
        _, ny = base.neighbors(zte, ztr, ytr)
        var = np.var(ny, axis=1)
        val = base.validation_mask(utr, train_ids, seed)
        pval, yval = ptr[val], ytr[val]
        block = {"sigma": sigma_block(pte, var, pval, yval, yte), "tail": tail_block(pte, var, yte),
                 "rs_diff": rs_diff(pte, var, yte)}
        pols = base.policies(pte, var, pval, yval, base.params())[0]
        block["baselines"] = {k: summarise(v, yte) for k, v in pols.items()}
        block["baselines"]["atlas_floor"] = summarise(floor_policy(pols["atlas"], pte), yte)
        if name == "paper":
            block["sweep"] = sweep_block(pte, var, pval, yval, yte)
        res["checkpoints"][name] = block
        print(name, "done", flush=True)
    res["simple_baselines"] = simple_baselines(Xte, yte, Xtr, ytr, utr, train_ids)
    print("simple done", flush=True)
    res["worked_example"] = worked_example(Xte, yte, Xtr, ytr, utr)
    print("example done", flush=True)
    res["independent_deletion"] = {}
    for domain in ("cmapss", "modbus", "laptop", "mobile", "server"):
        res["independent_deletion"][domain] = independent_deletion(domain)
        print(domain, "attribution done", flush=True)
    out = ROOT / "data" / "revision_round2.json"
    out.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
