# Review of `paper_reference_tone.md` (six-page copy), 2026-12-13

## How this review was produced

- Five seats written in one conversation by one model, which also wrote the rewrite under review. The seats are not independent, and their agreement is not corroboration.
- The sprint contract (paper-blind pre-commitment and its checkers), cross-model review and provenance tooling were **not** run.
- Venue not confirmed (`criteria_binding_unavailable`). Judged as a general IEEE-style conference paper.
- Cited references were not re-verified.
- Reproduced from code: Table III neighbor-σ and tuned columns on seeds 42–46, and the Table II ATLAS row, tuned cost, RMSE 15.42 and −σ correlation on seed 46. Other tables were not re-run.

## Editorial decision: Major Revision

The measurements reproduced, and the negative results are unusual and useful. The first contribution (neighbor spread causes lead-time failures) is stated too broadly: it depends on how neighbors are retrieved.

| Criterion | Judgement |
|---|---|
| Originality | PARTLY_MEETS |
| Methodological rigor | PARTLY_MEETS |
| Evidence sufficiency | PARTLY_MEETS |
| Argument coherence | PARTLY_MEETS |
| Writing quality | PARTLY_MEETS |

## The key check: how many engines supply the 10 neighbors

Retrieval takes the 10 nearest windows with no limit per engine (`server/atlas/amkb.py:286`, `scripts/revision/decision_grounding_reanalysis.py:85`). On the failing units of seeds 44 and 45 the 10 windows came from only 3 to 5 engines. Costs when the rerun allows at most one window per engine:

| Seed | Tuned rule | Published (failures) | One per engine (failures) | Paper's Min. σ |
|---|---|---|---|---|
| 42 | 1,580 | 1,910 (0) | 2,027.50 (0) | 2,255 |
| 43 | 1,580 | 1,700 (0) | 1,760 (0) | 2,072.50 |
| 44 | 1,585 | 5,015 (3) | 2,122.50 (0) | 2,432.50 |
| 45 | 1,635 | 3,060 (1) | 2,000 (0) | 2,380 |
| 46 | 1,695 | 1,817.50 (0) | 1,997.50 (0) | 2,197.50 |

- All four lead-time failures disappear.
- It is cheaper than the paper's own spread floor on all five seeds.
- It costs more than the published retrieval on seeds 42, 43 and 46, and beats the constant σ on only two seeds (43 and 46).
- The tuned rule is still cheaper on every seed, by 11–34% instead of 7–216%.
- This is a post hoc test on the same 100 test units. It needs a fresh test, as the paper says of its floor.

## Reviewer 1: Journal fit

**Strengths.** Plain reporting of where the system loses (Table III). An explicit list of what is not claimed (§III).

| ID | Severity | Finding | Fix |
|---|---|---|---|
| J1 | Major | §I never says what ATLAS does. The sentence saying it predicts RUL, grounds each prediction in historical cases and ranks actions was lost in the page cut. | Restore it. |
| J2 | Major | The title says "Adaptive" and "Cognition". §II says ATLAS performs no adaptation, and nothing about cognition is tested. | Retitle around what was measured. |
| J3 | Major | Breadth dilutes the message: compute domains on synthetic stress scores, the agent gate, the audit log and the phone-bridge defects do not support the main findings. | Shorten §IV-G and §VI-D to §VI-F, and spend the space on the decision results. |

## Reviewer 2: Methodology

**Strengths.** Threshold tuning uses held-out engines. Seeds, bootstrap intervals and a sensitivity sweep are reported. Rerun numbers matched.

| ID | Severity | Finding | Fix |
|---|---|---|---|
| M1 | Critical | Retrieval allows several windows from the same few engines, which drives the headline failures (table above). The paper neither reports nor controls engine diversity. | Report engines per query, add the per-engine variant and restate finding 1. |
| M2 | Major | "A tuned rule is cheaper on every seed" rests on point estimates. The bootstrap interval excludes zero on seeds 42, 44 and 45 only. | Give intervals per seed and say so in the abstract. |
| M3 | Minor | §IV-D says 20,631 memory windows and §VI-E says 17,737 vectors. The experiments use one padded window per cycle in memory; the latency test uses the pgvector store. | State both, and disclose the padding. |
| M4 | Minor | Latency is measured at k=5, while results use k=10. | Say why, or re-measure. |
| M5 | Minor | Only C_f, τ(continue) and C_ℓ are swept. C_b, C_d and the other lead times are fixed. | Sweep them, or state the limit. |

## Reviewer 3: Domain

**Strengths.** Honest comparison with stronger published predictors and a simple regressor (Table I).

| ID | Severity | Finding | Fix |
|---|---|---|---|
| D1 | Major | No standard uncertainty baseline (Monte Carlo dropout, deep ensemble or quantile regression), although the paper's subject is uncertainty for decisions. | Add one, or narrow the claim to a comparison with a constant. |
| D2 | Major | One subset, FD001, with one operating condition. | Run FD002–FD004, which also gives the fresh test for the retrieval change. |
| D3 | Major | §II does not say how retrieval here differs from similarity-based prognostics [18]. As I recall, that method takes one match per training unit; check the source. | Compare the retrieval designs directly. |
| D4 | Minor | Table I does not say whether published preprocessing and the RUL cap match. | Add a footnote. |

## Reviewer 4: Human and deployment view

**Strengths.** Human approval for every work order. Table V shows what an operator would see, chosen by a stated rule.

| ID | Severity | Finding | Fix |
|---|---|---|---|
| H1 | Major | Cited cases are offered as something to check, but several cases from one engine can look like independent agreement to an operator. | Show the number of distinct engines with each recommendation. |
| H2 | Minor | "Explainable" is not tested with users, as §VI-C states. | Keep the statement and reconsider the word in the title. |
| H3 | Minor | Figure 1 labels are unreadable at 2.9 in. | Redraw with larger text or fewer boxes. |

## Devil's Advocate

**Strongest counter-argument.** The paper concludes that uncertainty from retrieved cases collapses when neighbors agree on a wrong value. What it shows is that this retriever collapses when it may count the same few engines several times. Change one rule and every reported failure goes away, so the most memorable finding is a property of an unexamined design choice. What survives is narrower: the retrieval spread does not reliably beat a constant, and a three-threshold rule is cheaper than the whole pipeline. A reader may then ask why the pipeline is needed at all.

| ID | Severity | Finding |
|---|---|---|
| DA1 | Critical (validated by the rerun) | Finding 1 and the conclusion attribute to label spread a failure caused by unrestricted retrieval. |
| DA2 | Major | §VIII says "several parts do not beat a simpler alternative: neighbor spread alone is..." The neighbor spread is cheaper than the constant on seeds 42, 43 and 46, so the sentence overstates the result. The last edit introduced it. |
| DA3 | Minor | The defect list reports that an earlier manuscript described code that did not exist. It is candid, but it supports no finding and invites doubt. |

**Not a defect:** the illustrative costs and simulated data are disclosed clearly and repeatedly.

## Synthesis

**Raised by more than one seat:** retrieval diversity (M1, H1, DA1); title and scope against evidence (J2, J3, H2).

**Tension:** the journal seat wants material cut, while the methodology and domain seats ask for new experiments. Shortening §VI-D to §VI-F frees the space.

## Revision roadmap

| # | Item | From | Effort |
|---|---|---|---|
| 1 | Restore the "what ATLAS does" sentence | J1 | Minutes |
| 2 | Fix the conclusion's overstated sentence | DA2 | Minutes |
| 3 | Add the per-engine result and restate finding 1, abstract and conclusion | M1, DA1 | Hours; numbers above |
| 4 | Report per-seed intervals against the tuned rule | M2 | Hours; reproducible |
| 5 | Explain 20,631 vs 17,737 and k=5 vs k=10 | M3, M4 | Minutes |
| 6 | Retitle | J2, H2 | Your decision |
| 7 | Cut side material | J3, DA3 | Hours |
| 8 | Add an uncertainty baseline and FD002–FD004 | D1, D2 | Days; needs training |
| 9 | Compare with the retrieval in [18], footnote Table I, redraw Figure 1 | D3, D4, H3 | Hours |

## Outside the review (author checks)

- The Acknowledgment is new text that no author has confirmed.
- A few phrases follow the reference paper closely.
- J1 and DA2 are faults only in the new copy. The other findings also apply to your original `paper.md`.
