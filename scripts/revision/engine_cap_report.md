# One-window-per-engine limit on FD002, FD003 and FD004

## Answer
The pre-specified rule in [engine_cap_protocol.md](engine_cap_protocol.md) says the limit is
**supported** (helps on FD002 and FD004, no effect on FD003). **The evidence behind that is very weak,
and I would not claim in the paper that the limit helps.**

- No pooled cost interval excludes zero. Seed by seed, the limit is significantly cheaper on 0 of 15
  seeds and significantly more expensive on 3 (FD003 seed 45, FD004 seeds 42 and 44).
- Both *helps* verdicts come only from failure counts, where the rule counts a difference of one.
  FD002 goes from 4 to 3: one engine stops failing once. FD004 goes from 14 to 11: the same six engines
  fail in both arms, and three of them fail on one seed fewer. FD004 seed 44 has one failure more.
- The five seeds score the same test engines, so these counts are not independent trials. No interval
  was pre-specified for them.
- With the limit, ATLAS still costs more than the tuned threshold rule on all 15 seeds; the interval is
  entirely below zero on 14.
- The FD001 problem (one engine supplying most neighbors) was not what failed here: failed queries
  without the limit already drew on 5 to 10 distinct engines.

## Per seed (paper cost model)
Cost is the total over test engines. Failures are lead-time failures, unrestricted / capped / tuned.
Intervals are 95% paired bootstrap, in percent. In the first interval, positive means capped is cheaper;
in the last two, negative means that arm costs more than the tuned rule.

| Subset | Seed | Unrestricted | Capped | Tuned | Failures | Capped vs unrestricted | Unrestricted vs tuned | Capped vs tuned |
|---|---|---|---|---|---|---|---|---|
| FD002 | 42 | 6235 | 6305 | 4745 | 1 / 1 / 0 | [-5.8, 3.0] | [-81.9, -5.5] | [-83.6, -7.3] |
| FD002 | 43 | 5272 | 5388 | 4625 | 0 / 0 / 0 | [-9.9, 4.5] | [-25.6, -4.5] | [-28.5, -6.7] |
| FD002 | 44 | 6215 | 5918 | 4280 | 1 / 1 / 0 | [-1.2, 11.9] | [-100.7, -14.8] | [-93.9, -8.9] |
| FD002 | 45 | 6728 | 5888 | 4450 | 2 / 1 / 0 | [-5.1, 34.9] | [-122.6, -5.8] | [-85.3, -5.0] |
| FD002 | 46 | 6130 | 6008 | 4580 | 0 / 0 / 0 | [-4.8, 8.4] | [-50.6, -20.8] | [-46.6, -18.6] |
| FD003 | 42 | 1888 | 2122 | 1352 | 0 / 0 / 0 | [-38.9, 6.4] | [-78.5, -14.4] | [-110.4, -26.2] |
| FD003 | 43 | 2020 | 1965 | 1470 | 0 / 0 / 0 | [-16.6, 19.2] | [-77.4, -10.0] | [-72.5, -7.3] |
| FD003 | 44 | 1525 | 1708 | 1368 | 0 / 0 / 0 | [-33.3, 3.0] | [-35.2, 4.7] | [-55.7, -6.7] |
| FD003 | 45 | 1645 | 1895 | 1302 | 0 / 0 / 0 | [-38.4, -0.4] | [-57.4, -7.8] | [-89.8, -18.9] |
| FD003 | 46 | 1788 | 1835 | 1368 | 0 / 0 / 0 | [-17.9, 10.9] | [-64.4, -10.6] | [-70.1, -12.0] |
| FD004 | 42 | 7160 | 7865 | 4352 | 1 / 1 / 0 | [-19.3, -3.2] | [-118.3, -29.0] | [-137.9, -43.7] |
| FD004 | 43 | 8762 | 7928 | 5995 | 3 / 2 / 2 | [-5.6, 29.1] | [-102.0, -19.3] | [-102.1, 10.3] |
| FD004 | 44 | 6298 | 7710 | 5135 | 1 / 2 / 1 | [-61.3, -1.1] | [-42.3, -10.3] | [-104.0, -20.0] |
| FD004 | 45 | 8488 | 7862 | 4942 | 3 / 2 / 1 | [-9.5, 27.9] | [-150.7, -25.3] | [-119.4, -25.4] |
| FD004 | 46 | 10928 | 9045 | 5142 | 6 / 4 / 1 | [-2.6, 37.6] | [-221.1, -42.0] | [-189.5, -0.2] |

## Per subset (the verdict)
Mean cost over the 5 seeds, failures summed over them, saving of capped over unrestricted.

| Cost model | Subset | Unrestricted | Capped | Tuned | Saving, % [95% CI] | Failures | Verdict |
|---|---|---|---|---|---|---|---|
| paper | FD002 | 6116 | 5901 | 4536 | 3.5 [-1.6, 10.2] | 4 / 3 / 0 | helps |
| paper | FD003 | 1773 | 1905 | 1372 | -7.4 [-19.2, 1.4] | 0 / 0 / 0 | no effect |
| paper | FD004 | 8327 | 8082 | 5114 | 2.9 [-4.8, 9.8] | 14 / 11 / 5 | helps |
| with discarded life (secondary) | FD002 | 6153 | 6006 | 5562 | 2.4 [-2.4, 9.1] | 4 / 3 / 4 | helps |
| with discarded life (secondary) | FD003 | 1670 | 1675 | 1510 | -0.3 [-5.2, 4.7] | 0 / 0 / 0 | no effect |
| with discarded life (secondary) | FD004 | 7833 | 7725 | 5758 | 1.4 [-5.3, 7.6] | 15 / 13 / 6 | helps |

The limit changed the neighbor set for most queries (177-216 of 259 on FD002, 85-97 of 100 on FD003,
209-228 of 248 on FD004), so the null cost result is not because it rarely applied.

## Other baseline worth knowing
The untuned cascade (replace below 30, schedule below 60) had no lead-time failure on any subset or
seed. Its mean cost was 5664 / 2020 / 4975 on FD002 / FD003 / FD004, so it was cheaper than both ATLAS
arms on FD002 and FD004.

## Checks
- A second evaluation run gave identical results (it only added the list of failed engines).
- Retraining FD003 seed 42 from scratch gave weights identical to the first run.
- RMSE against raw test RUL is 26-29 on FD002 and FD004, because 57 of 259 and 67 of 248 test engines have
  RUL above the 125 training cap. Against RUL clipped at 125 it is 13.7-14.4 (FD002), 13.2-15.6 (FD003)
  and 14.8-16.5 (FD004), so the models trained normally.

## One thing to check outside this test
The neighbor variance here uses **unclipped** memory labels, as the FD001 analysis does
(`run_ablations.py`, `decision_grounding_reanalysis.load_data`). `scripts/populate_amkb.py` stores labels
clipped at 125 for the live memory, so the evaluated retrieval differs from the deployed one. What
clipping changes was measured afterwards, as an exploratory run: [label_clip_report.md](label_clip_report.md).

## How to reproduce
```
conda run -n myenv python scripts/revision/engine_cap_fd234.py
```
It trains any missing `data/models/fd00x_seed{42..46}.pt` (about 3 hours here with 3 workers) and
writes `data/revision_engine_cap_fd234.json`. The checkpoints are git-ignored. No FD001 checkpoint or
metrics file is written.
