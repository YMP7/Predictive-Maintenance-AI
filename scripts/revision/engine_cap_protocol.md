# Pre-specified test of the one-window-per-engine retrieval limit (FD002, FD003, FD004)

Written and committed on 2026-12-13, before any model was trained or evaluated on FD002, FD003 or
FD004. The limit was chosen after seeing FD001 test results, so FD001 is not part of this test.
No earlier result for these three subsets exists in the repository. Run once; no setting below
changes after the first test result.

## Arms
Both use the same checkpoint, queries and memory; only neighbor selection differs.
- **Unrestricted**: the k=10 training windows nearest by cosine distance.
- **Capped**: walk the same ranking and keep at most one window per training engine until 10 are kept.

## Data and model
- Memory: every cycle of every `train_FD00x` engine of the same subset. Queries: the last 30 cycles of
  each `test_FD00x` engine.
- Same 14 sensors as FD001 for all subsets, window 30, labels capped at 125 for training. Memory and
  tuning labels are the uncapped RUL, as in the FD001 analysis.
- **Normalization**: min-max per operating condition, fit on all training engines of the subset, applied
  to train and test, clipped to [0, 1]. The condition is `op_set_1` rounded to an integer (6 values in
  FD002/FD004, 1 in FD003). A sensor constant within a condition maps to 0. With one condition this is
  exactly the FD001 normalization.
- Training: `server/atlas/train_rul.train`, 50 epochs, batch 256, lr 1e-3, hidden 64, 2 layers,
  dropout 0.2, best validation-MSE epoch, seeds 42-46, 80/20 engine split per seed.
  Checkpoints: `data/models/fd00x_seed{s}.pt`. All 15 runs are reported; none is retrained or dropped.

## Decision, cost and baselines (unchanged from FD001)
- Monte Carlo decision (1000 samples, RNG seed 42), sd = std of the 10 neighbor labels.
- c_f=1000, c_b=50, c_d=5, urgency soon/now/replace = 1/1.5/2, lead times
  continue/soon/now/replace = 30/10/3/0. Lead-time failure: true RUL <= the chosen action's lead time.
- Baselines: fixed rule (<30), cascade (<30, <60), threshold rule tuned on each checkpoint's validation
  engines.
- Secondary cost model: adds discarded-life cost 50/125 per cycle.

## Outcomes, judged per subset on the primary cost model
- **Cost**: per test engine, average the cost over the 5 seeds in each arm. Bootstrap engines
  (2000 resamples, seed 0) for the saving `100*(unrestricted - capped)/unrestricted`.
  Better if the 95% interval is entirely above 0, worse if entirely below 0, else no clear difference.
- **Failures**: lead-time failures summed over the 5 seeds. Better if the capped total is lower, worse
  if higher, else same.
- **Subset verdict**: *helps* = at least one of the two is better and neither is worse;
  *hurts* = at least one is worse and neither is better; *trade-off* = one better, one worse;
  *no effect* = neither.
- **Overall**: the limit is supported only if at least 2 of the 3 subsets say *helps* and none says
  *hurts* or *trade-off*. Anything else is reported as not supported.

Also reported, not part of the verdict: per-seed cost, failures and bootstrap intervals (capped vs
unrestricted, and each arm vs the tuned rule), the secondary cost model, and distinct engines per query.
