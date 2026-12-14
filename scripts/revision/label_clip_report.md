# What clipping the memory labels at 125 changes

Exploratory. Run after the FD001 to FD004 results were known, so it tests nothing. The evaluation scripts
take the neighbor variance over unclipped RUL labels; `scripts/populate_amkb.py` stores labels clipped at
125 for the live memory. Only those labels differ between the two runs. Numbers are in
`data/revision_label_clip.json`.

## Answer
- **Cost falls on all four subsets, and lead-time failures do not change on any seed.**
- **ATLAS still does not significantly beat the tuned threshold rule on any seed.**
- **The intervals get too narrow.** Coverage of the true (clipped) RUL drops well below nominal.
- **The confidence-error link survives** when the error is measured on the same 0-125 scale.
- **The engine-cap verdicts on FD002 to FD004 are the same** (helps, no effect, helps).

## Why cost falls
39% (FD001, FD002) and 49% (FD003, FD004) of memory windows have labels above 125. The model is trained
and sampled on 0-125, so spread above 125 only widens sigma. Median sigma roughly halves, and fewer
engines with more than 30 cycles left get maintenance (mean per seed: 9.0 to 2.8 on FD001, 31 to 24 on
FD002, 11 to 7 on FD003, 45 to 21 on FD004).

## Cost, mean over 5 seeds
| Subset | Arm | Unclipped | Clipped | Saving, % [95% CI] | Tuned rule | Failures, both runs |
|---|---|---|---|---|---|---|
| FD001 | unrestricted | 2700 | 2330 | 13.7 [6.5, 24.9] | 1615 | 4 |
| FD001 | capped | 1982 | 1566 | 21.0 [10.5, 33.2] | 1615 | 0 |
| FD002 | unrestricted | 6116 | 5676 | 7.2 [4.1, 11.1] | 4536 | 4 |
| FD002 | capped | 5901 | 5532 | 6.2 [3.7, 9.3] | 4536 | 3 |
| FD003 | unrestricted | 1773 | 1522 | 14.1 [6.2, 23.8] | 1372 | 0 |
| FD003 | capped | 1905 | 1560 | 18.1 [9.5, 30.0] | 1372 | 0 |
| FD004 | unrestricted | 8327 | 6918 | 16.9 [11.3, 24.6] | 5114 | 14 |
| FD004 | capped | 8082 | 6464 | 20.0 [13.9, 27.6] | 5114 | 11 |

Unrestricted ATLAS is significantly costlier than the tuned rule on 17 of 20 seeds unclipped and 9 of 20
clipped.

On FD001 only, clipped ATLAS is cheaper than the tuned rule in point estimate on some seeds (43 and 46
unrestricted; 43 to 46 capped). So "the tuned rule is cheaper on every seed" depends on the unclipped
labels. No such interval excludes zero, and the capped FD001 numbers are post hoc twice over.

## Confidence against error
Spearman correlation, unrestricted, mean over 5 seeds. More negative is better.

| Subset | Unclipped labels, raw error (as in the paper) | Clipped labels, raw error | Unclipped labels, clipped error | Clipped labels, clipped error |
|---|---|---|---|---|
| FD001 | -0.45 | -0.37 | -0.40 | -0.42 |
| FD002 | -0.56 | -0.29 | -0.38 | -0.46 |
| FD003 | -0.45 | -0.35 | -0.30 | -0.46 |
| FD004 | -0.48 | -0.12 | -0.10 | -0.51 |

"Raw error" is against the true test RUL, which the model cannot reach above 125. Those engines have large
error and, with unclipped labels, widely spread neighbors, so part of the paper's correlation comes from
the cap itself. On FD004 nearly all of it does (-0.48 becomes -0.10).

## Interval coverage
Share of true RUL (clipped at 125) inside the central interval, unrestricted, mean over 5 seeds.

| Subset | 50% nominal, unclipped / clipped | 90% nominal, unclipped / clipped |
|---|---|---|
| FD001 | 63 / 40 | 87 / 78 |
| FD002 | 62 / 41 | 89 / 80 |
| FD003 | 59 / 35 | 88 / 71 |
| FD004 | 65 / 34 | 87 / 70 |

## Paper numbers that changed (FD001 checkpoint, seed 46)
| Quantity | Before | Clipped |
|---|---|---|
| Median sigma, cycles | 20.6 | 10.3 |
| Mean confidence | 0.035 | 0.053 |
| Confidence-error Spearman (raw error) | -0.51 | -0.43 |
| ATLAS cost (tuned rule 1695) | 1817.5 | 1637.5 |
| Saving vs tuned rule, % [95% CI] | [-24.3, 5.8] | [-0.4, 10.9] |
| 90% interval coverage | 87% | 78% |
| Lead-time failures | 0 | 0 |

The unclipped run reproduces the committed values.

## Recommendation
Use clipped labels. They match the training target, the sampling range and the deployed memory, and that is
the reason to give, not the lower cost. Report the lower coverage with them.

**Applied.** The paper's two analysis scripts now clip the labels, and `docs/paper/ieee/` carries the new
numbers. The "unclipped" columns above are what the paper reported before that.

Not rerun: the ablation study (`run_ablations.py` still uses unclipped labels).

## How to reproduce
```
conda run -n myenv python scripts/revision/label_clip_check.py <dir with best_model_seed42..46.pt>
```
Run `engine_cap_fd234.py` first for the FD002 to FD004 checkpoints. The FD001 seed checkpoints are
git-ignored; `train_seed_checkpoints.py` makes them.
