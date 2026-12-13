---
title: "ATLAS: An Adaptive Machine Cognition Platform for Explainable Predictive Maintenance"
---

::: {custom-style="Author"}
Monish Prasanna Yegireddy  
Department of CSE-AIML  
MLR Institute of Technology  
Hyderabad, India  
ymonishprasanna@gmail.com
:::

::: {custom-style="Author"}
Mukesh Soma  
Department of CSE-AIML  
MLR Institute of Technology  
Hyderabad, India  
somamukesh284@gmail.com
:::

::: {custom-style="Author"}
Yeshwanth Reddy Chelukala  
Department of CSE-AIML  
MLR Institute of Technology  
Hyderabad, India  
ryeshwanth800@gmail.com
:::

::: {custom-style="Author"}
Kalyan Ram Muppu  
Department of CSE-AIML  
MLR Institute of Technology  
Hyderabad, India  
kalyanram0504@gmail.com
:::

::: {custom-style="Author"}
Shaik. Gouse Pasha  
Department of CSE-AIML  
MLR Institute of Technology  
Hyderabad, India  
gousepasha@mlrinstitutions.ac.in
:::

::: {custom-style="Abstract"}
***Abstract*—A remaining-useful-life (RUL) estimate alone does not tell an operator what to do or why it should be trusted. This paper presents ATLAS, a predictive-maintenance framework with separate modules for RUL prediction, retrieval of similar run-to-failure cases, explanation and Monte Carlo simulation. Additionally, it ranks four maintenance actions by simulated cost, using the spread of the retrieved labels as uncertainty. We tested each component separately on NASA C-MAPSS FD001, which is itself simulated, with illustrative costs. Several did not perform better than a simpler alternative. On all five training seeds the decision graph costs 7–216% more than a threshold rule tuned on held-out engines, significantly so on three. Replacing the neighbor spread with one constant set from validation residuals raises cost on three seeds, none significantly, and removes the lead-time failures on the other two. On the failing units the 10 neighbors came from only 3–5 engines; a post hoc limit of one window per engine also removes the failures, leaving the graph 11–34% costlier than the tuned rule. The retrieval-based confidence score ranks errors about as well as the predicted RUL. Gradient boosting on window statistics predicts more accurately than our attention LSTM (RMSE 14.18 against 15.22). Occlusion sensor rankings lose much of their advantage on C-MAPSS under noise or channel swaps. We also report development defects and their guards. The framework is developed to support maintenance decisions, and every work order needs human approval.**

***Index Terms*—predictive maintenance, remaining useful life, explainable AI, decision support, maintenance cost, industrial IoT.**
:::

# Introduction

Unplanned equipment failure is costly, and many predictive-maintenance (PdM) systems stop at an RUL estimate or a threshold alarm. An operator must still decide what to do about the estimate, given its uncertainty and the cost of acting too early or too late, and whether it can be trusted at all. RUL studies on benchmarks such as NASA C-MAPSS [1] focus primarily on point accuracy [2]–[5], while a second line of work plans maintenance from prognostic outputs [6]–[10]. Thus there is a need for a framework which joins the two and provides evidence that an operator can check, namely the historical cases behind an estimate.

ATLAS predicts RUL, grounds each prediction in labeled historical cases and ranks maintenance actions by simulated expected cost. Machines are connected through adapters, each domain has its own encoder weights and memory, and RUL estimates and maintenance decisions are produced only for assets with run-to-failure data (C-MAPSS and a simulated pump). We contribute the following findings:

1. The label spread of retrieved neighbors depends on how they are retrieved. With the 10 nearest windows a few engines can count several times, and lead-time failures occur on two training seeds; one window per engine removes them but raises cost on the other three.
2. A threshold rule tuned on the same predictions costs less than the Monte Carlo decision graph at the main cost setting on every seed, significantly on three.
3. A retrieval-based confidence score ranks errors about as well as the predicted RUL, and its similarity term does not help.
4. A deletion test that reuses the attribution method's own perturbation can overstate how well a sensor ranking holds.
5. Nearly all defects logged while building the pipeline produced plausible numbers by the wrong method.

# Literature Survey

**RUL Prediction** – Saxena *et al.* introduced the C-MAPSS turbofan benchmark and the asymmetric prognostics and health management (PHM) score [1]. On its FD001 subset a long short-term memory (LSTM) network reports a root-mean-square error (RMSE) of 16.14 [2], a later convolutional network 12.61 [3] and an attention LSTM 12.33 [5]. Attention-based deep models are a common design [4], and transformers have been applied to the newer N-CMAPSS data [11]. ATLAS uses a plain LSTM with additive attention [12], since this work concerns the steps that follow prediction.

**Decisions from Prognostics** – Mitici *et al.* estimated a RUL distribution using a convolutional network and Monte Carlo dropout, optimized replacement times for one or several engines and reported 53% lower cost than time-based maintenance [7]. Lee and Mitici gave such a distribution to a deep reinforcement learning policy and reported 29.3% lower total cost than replacing at the mean estimated RUL [8]. Nguyen and Medjaher converted LSTM prognostics into failure probabilities over several horizons [6], de Pater *et al.* scheduled an engine fleet from alarms on imperfect prognostics [9], and Özcan coupled interpretable ensemble prediction with maintenance scheduling [10]. The planner in ATLAS is simpler: it selects one of four actions for one unit, from a Gaussian whose spread is obtained from retrieved cases.

**Explanation** – Cummins *et al.* observed that explanation quality in PdM lacks standard evaluation [13], and Kobayashi and Alam used attribution to build trust in a digital twin for RUL [14]. ATLAS attributes by occlusion [15], which is cheaper than SHAP [16] and also model-agnostic.

**Uncertainty and Memory** – Monte Carlo dropout [17] is a standard way to obtain predictive uncertainty; ATLAS instead uses the label spread of retrieved cases, and the two are not compared. Retrieving similar trajectories is the basis of similarity-based prognostics [18], retrieval-augmented models keep knowledge in an external store [19], and Monte Carlo simulation is an established way to compare maintenance policies [20].

**Cross-Domain Transfer** – LAMA-Net aligns latent representations across C-MAPSS subsets using maximum mean discrepancy [21], [22], and transfer component analysis learns domain-invariant features [23]. ATLAS performs no adaptation; it partitions memory by domain. MetroPT [24] is a planned real-data target.

# Problem Formulation

To address this problem, the proposed framework focuses on:

- Obtaining readings from different machines through a common interface.
- Grounding each estimate in labeled cases which the operator can inspect.
- Ranking maintenance actions by simulated expected cost, with human approval for every work order.
- Testing each component against a simpler alternative.

This work does not claim state-of-the-art RUL accuracy, a cost advantage over a tuned threshold rule, or validation on real run-to-failure data. C-MAPSS is simulated [1], as is our pump data.

# Solution to the Problem

## System Overview

The proposed framework consists of multiple stages, as shown in Fig. 1. Data flows from a machine through its adapter to the world model, the memory, the explanation engine, the simulation and the decision graph, with an optional agent safety gate at the end. A learning engine retrains the world model offline.

![**Fig. 1.** ATLAS architecture. The world model yields a 32-d state and a RUL estimate; memory and occlusion attribution ground the estimate; Monte Carlo simulation and the decision graph rank maintenance actions.](figure1.png){width=2.9in}

## Data Ingestion and Adapter Layer

An adapter for each machine returns a normalized reading containing the domain, machine id, timestamp, health index in \[0,1\], features, raw channels and an optional RUL label. Adapters are available for C-MAPSS (14 informative sensors), laptop, Android mobile, server and Modbus TCP, including a motor pump whose simulator can run to failure. For C-MAPSS the health index is computed from the RUL label, $1-\min(\mathrm{RUL},125)/125$, so it is used only for display and does not enter any reported result.

## World Model

The world model processes a window of $L=30$ steps with $D$ features using a two-layer LSTM (hidden size 64), giving $h_1,\dots,h_L$. Additive attention [12] then computes

$$\begin{gathered} a_t = v_a^{\top}\tanh(W_a h_t + b_a),\\ \alpha_t=\frac{\exp(a_t)}{\sum_{j=1}^{L}\exp(a_j)},\qquad c=\sum_{t=1}^{L}\alpha_t h_t, \end{gathered} \qquad (1)$$

and linear layers produce the 32-dimensional state and the RUL estimate, clamped at zero:

$$z = W_z c + b_z \in \mathbb{R}^{32},\qquad \hat{y} = \max\!\big(0,\; w^{\top} z + b\big). \qquad (2)$$

RUL targets are clipped at 125 cycles; training uses mean-squared error with Adam, a unit-level 80/20 split, early stopping and a single evaluation on the official test set using the last window of each test unit.

## Adaptive Machine Knowledge Base (AMKB)

Past experiences are stored in a pgvector index with the domain, machine id, cycle, the 32-d state, the ground-truth RUL label and, separately, the RUL predicted by the model. For a query state $z_q$ the cosine distance to a stored $z_i$ is

$$d(z_q,z_i)=1-\frac{z_q\cdot z_i}{\lVert z_q\rVert_2\,\lVert z_i\rVert_2}. \qquad (3)$$

By default the $k=10$ nearest labeled neighbors are retrieved, excluding the record of the query itself. An explanation may cite only experiences with ground-truth labels, and never the predictions of the model. Retrieval is partitioned by domain. The FD001 experiments search an in-memory copy with one window per training cycle (20,631 windows of the 100 training engines, early ones zero-padded). The queries are the last windows of the 100 test engines, so none can retrieve its own history. Neighbors are not limited per engine. A 16-d per-unit fingerprint (Machine DNA) also supports similarity search between units; no reported result uses it.

## Explanation and Confidence Scoring

Let $d_1,\dots,d_k$ be the cosine distances to the retrieved neighbors, $\bar s=\frac1k\sum_i 1/(1+d_i)$ their mean similarity and $\sigma^2$ the variance of their RUL labels. The confidence score is given by

$$\mathcal{C}=\bar s\cdot\frac{1}{1+\sigma^{2}}. \qquad (4)$$

Since $\sigma^2$ is expressed in cycles^2^ (the median $\sigma$ on the test set is 20.6 cycles), $\mathcal C$ takes small values (mean 0.035) and is in effect a decreasing function of neighbor spread. It is a ranking score, not a probability. Attribution occludes one sensor channel over the whole window and ranks the channels by the resulting change in $\hat y$. A C-MAPSS channel is set to 0, which is its training minimum after min-max scaling, while other domains use the training population mean. Explanation text comes from a template.

## Monte Carlo Simulation and Decision Graph

Given $\hat y$ and $\sigma^2$, the simulator draws $M=1000$ samples $y^{(m)}\sim\mathcal N(\hat y,\sigma^2)$ clipped to $[0,125]$. Four actions $a\in\mathcal A$ are evaluated (continue, schedule soon, schedule now, replace immediately) with lead times $\tau(a)=30,10,3,0$ cycles. The sample cost is

$$C(y,a)=\begin{cases}C_{f}, & y\le\tau(a)\\ 0, & y>\tau(a),\ a=\text{continue}\\ C_{b}+C_{d}\,u(a), & \text{otherwise}\end{cases} \qquad (5)$$

In which $C_f=\$1000$, $C_b=\$50$, $C_d=\$5$ and $u(a)\in\{1,1.5,2\}$ is the urgency multiplier for soon, now and replace respectively. These values and the lead times are our own illustrations. Expected cost, failure probability and cost dispersion are

$$\begin{gathered} \mathbb E[C(a)]=\tfrac1M\sum_m C(y^{(m)},a),\\ p_f(a)=\tfrac1M\sum_m \mathbb I\big(y^{(m)}\le\tau(a)\big),\\ \sigma_C(a)=\sqrt{\tfrac1M\sum_m\big(C(y^{(m)},a)-\mathbb E[C(a)]\big)^2}, \end{gathered} \qquad (6)$$

and the recommendation is the lexicographic minimum

$$a^{*}=\arg\min_{a\in\mathcal A}\big(\mathbb E[C(a)],\,p_f(a),\,\sigma_C(a),\,\mathrm{name}(a)\big), \qquad (7)$$

so that a tie in cost favors the action which is less likely to fail. There is no separate hard safety override, and every recommendation is produced by Eq. (7) alone.

## Learning Engine and Agent Safety Gate

Retraining is performed in seeded batches. A candidate model is promoted only if its validation RMSE is within 3% of the best model ever promoted, so the tolerance cannot accumulate across runs. In 24 gated runs across five domains (three epochs each, on copies of the shipped checkpoints), 14 candidates were promoted and 10 rejected. A language-model assistant can propose work orders only through a structured tool which is tied to a live alert and to an allowed action for its fault type. Every order requires role-checked human approval, and the agent cannot actuate a machine. Inferences, decisions, promotions and work orders are recorded in an append-only, hash-chained audit log.

# Experimental Setup

**Data.** FD001 has 100 training and 100 test engines, one operating condition and one fault mode [1]. A simulated motor-pump wear model generates run-to-failure data on six channels (temperature, vibration, current, speed, pressure, power factor). It provides 100 training units (80/20 split by unit) and 50 held-out units cut at a random cycle, evaluated on the last 30-cycle window with truth capped at 125. Laptop, mobile and server results also use synthetic data only. Live adapters run on a laptop and an Android phone, but no reported number uses their data. For each of these three compute domains a seeded generator produces 1,250 windows of 30 steps × 5 channels, of which the first 1,000 form the memory and the last 250 the queries. Each encoder is pretrained by next-step prediction and stress-score regression. On these domains $\hat y$ is therefore a stress score and Eqs. (5)–(7) do not apply, although the software still computes an action there. The retrieval label is a stress composite in \[0,1\] (for the laptop, $0.7\,\mathrm{cpu}+0.3\,\mathrm{mem}$), and not a time to failure.

**Metrics.** We report RMSE and the asymmetric PHM score [1],

$$S=\sum_{e_i<0}\big(e^{-e_i/13}-1\big)+\sum_{e_i\ge0}\big(e^{e_i/10}-1\big),\quad e_i=\hat y_i-y_i. \qquad (8)$$

Confidence is assessed by the Spearman correlation $r_s$ between $\mathcal C$ and $|\hat y-y|$ with a 95% bootstrap confidence interval (CI, 2,000 resamples), and by the coverage of central intervals of $\mathcal N(\hat y,\sigma^2)$. The error inflation of cross-domain retrieval is $\mathrm{RMSE}_{\mathrm{cross}}/\mathrm{RMSE}_{\mathrm{within}}$, where each query is predicted as the mean label of its 5 nearest latent neighbors.

**Attribution test.** We perturb the $k$ top-ranked sensors and, separately, $k$ random sensors (mean of 20 sets), and count the test cases in which the top-ranked set moves $\hat y$ more. Three perturbations are used: the occlusion which produced the ranking; Gaussian noise with the standard deviation of the channel (20 draws); and replacement by the same channel from the window of another case (20 donors).

**Simple predictors.** Ridge regression (penalty 1) and gradient boosting (scikit-learn defaults) are fitted to the mean, last value and slope of each sensor over the window, using the same unit splits as the LSTM.

**Decision baselines.** We compare four baselines. (i) A fixed rule which replaces when $\hat y<30$ and otherwise continues. (ii) A cascade which replaces below 30 and schedules soon below 60. (iii) A tuned rule with three thresholds (replace < schedule now < schedule soon) from $\{0,5,\dots,100\}$, chosen to minimize mean cost on the 20 held-out validation engines of the checkpoint, so that no test outcome is used. (iv) To isolate the retrieved spread, the decision graph with one $\sigma$ for all units, equal to the RMSE of the checkpoint on its validation engines (11.2–13.4 cycles). A post hoc variant allows at most one neighbor window per engine. All policies are charged by Eq. (5) against the true test RUL. A second charge adds discarded life, $C_\ell\,(y-\tau(a))$ per executed maintenance with $C_\ell=\$0.40$ per cycle, and "life-aware" denotes the decision graph with that charge inside its expected cost. A sweep covers $C_f\in\{250,500,1000,2000,4000\}$, $\tau(\text{continue})\in\{15,20,30\}$ and $C_\ell\in\{0,0.4\}$, re-optimizing each policy that allows it. Savings are reported with a paired bootstrap 95% CI.

**Protocol.** Training seeds 42–46 each fix their own unit split, and accuracy is reported as mean ± standard deviation over them. The single-checkpoint ablations use the seed-46 model (RMSE 15.42, PHM 394.7). Retraining with seed 46 reproduces that model exactly, so it is not an independent replicate of the ablation results. All runs are CPU-only (10 cores, PyTorch).

# Results and Discussion

## RUL Prediction Output

: TABLE I. Test-set accuracy (FD001: 100 units; simulated pump: 50 held-out units).

| Model | RMSE | PHM score |
|:--|:--|:--|
| *FD001, ours (5 seeds)* |  |  |
| LSTM, linear head | 15.34 ± 0.60 | 426.1 ± 83.6 |
| LSTM + attention (used by ATLAS) | 15.22 ± 0.31 | 375.0 ± 21.9 |
| Gradient boosting, window statistics | 14.18 ± 0.44 | 280.4 ± 19.7 |
| Ridge regression, window statistics | 20.50 ± 0.09 | 1,022 ± 51 |
| *FD001, as published* |  |  |
| LSTM [2] | 16.14 | 338 |
| Deep convolutional network [3] | 12.61 | 273.7 |
| Attention LSTM [5] | 12.33 | 200 |
| *Simulated pump* |  |  |
| LSTM + attention (5 seeds) | 7.71 ± 0.27 | 42.4 ± 3.0 |
| Constant-mean baseline | 40.51 | 13,440 |

Table I shows the test-set accuracy. Attention lowers the variation of the PHM score across seeds (coefficient of variation 5.8% against 19.6%). Our LSTM has a lower RMSE than [2] but a higher PHM score. The newer published models [3], [5] are clearly better, and so is gradient boosting on 42 window statistics, at a fraction of the effort. We retain the LSTM for its 32-d state; other encoders were not tested for retrieval. The pump figure shows fit to our own simulator only.

## Decision Output

: TABLE II. Decision policies on 100 FD001 test units (ablation checkpoint). Actions: continue/soon/now/replace; Fail.: lead-time failures; Disc.: remaining-life cycles discarded by executed maintenance; costs in \$ by Eq. (5) and with the discarded-life charge added.

| Policy | Actions | Fail. | Disc. | Cost | + life |
|:--|:--|:--|:--|:--|:--|
| Fixed (< 30) | 76/0/0/24 | 2 | 424 | 3,440 | 3,610 |
| Cascade (30/60) | 65/11/0/24 | 0 | 845 | 2,045 | 2,383 |
| Tuned (10/20/45) | 70/17/8/5 | 0 | 470 | 1,695 | 1,883 |
| ATLAS, neighbor $\sigma$ | 68/14/13/5 | 0 | 718 | 1,817.50 | 2,104.70 |
| ATLAS, constant $\sigma$ | 66/2/5/27 | 0 | 870 | 2,017.50 | 2,365.50 |
| ATLAS, life-aware | 71/14/13/2 | 0 | 437 | 1,637.50 | 1,812.30 |

**Comparison with threshold rules.** In Table II the fixed rule pays for 24 replacements at \$60 and for two units which it continued at true RUL 28 and 29, at \$1,000 each. Therefore, the 47% saving of ATLAS against it rests on two units. Against the tuned rule ATLAS costs 7.2% more (95% CI: 5.8% less to 24.3% more), or 11.8% more once discarded life is charged. Table III shows a similar pattern on the other seeds: ATLAS saves 25–73% against the fixed rule but costs 7–216% more than the tuned rule. That excess is 21% on seed 42 (CI: 5.8–44.1%), 216% on seed 44 (43.9–447%) and 87% on seed 45 (12.9–221%); on seed 43 it is 7.6% (6.3% less to 25.7% more). It is therefore clear on three seeds only. Against the cascade it saves 7–18% on seeds 42, 43 and 46 and costs 148% and 52% more on seeds 44 and 45. Over the 30 sweep settings on the ablation checkpoint it performs better than the tuned rule in 12, the fixed rule in 18 and the cascade in 22. Where failure is expensive ($C_f\geq2000$ and $\tau(\text{continue})\geq20$, eight settings with both values of $C_\ell$) it costs 4–59% more than the tuned rule.

The tuned rule needs held-out engines to fit its thresholds; the decision graph fits none but needs a filled memory to supply $\sigma$.

: TABLE III. Cost in \$ by Eq. (5) on each training seed, with lead-time failures in parentheses where any occur. One/engine: neighbor $\sigma$ with at most one window per engine (post hoc).

| Seed | Fixed | Cascade | Tuned | Neighbor $\sigma$ | Constant $\sigma$ | One/engine |
|:--|:--|:--|:--|:--|:--|:--|
| 42 | 2,560 (1) | 2,055 | 1,580 | 1,910 | 1,955 | 2,027.50 |
| 43 | 6,260 (5) | 2,085 | 1,580 | 1,700 | 1,895 | 1,760 |
| 44 | 7,200 (6) | 2,025 | 1,585 | 5,015 (3) | 1,777.50 | 2,122.50 |
| 45 | 9,080 (8) | 2,015 | 1,635 | 3,060 (1) | 1,842.50 | 2,000 |
| 46 | 3,440 (2) | 2,045 | 1,695 | 1,817.50 | 2,017.50 | 1,997.50 |

**Life-aware cost.** When re-optimized with the discarded-life charge, ATLAS costs 3.8% less than the tuned rule with that charge (95% CI: 0.9% more to 12.0% less). It also costs \$180 less than plain ATLAS by Eq. (5) itself. The difference is exactly three units (true RUL 66, 87 and 128) which plain ATLAS replaced and the life-aware policy left running. The neighbors of these units disagreed widely ($\sigma$ of 53–67 cycles). Under Eq. (5) an early replacement costs only \$60, so continuing loses once the sampled probability of failing within 30 cycles passes about 6%, which such a spread easily does. The excess is specific to these units: averaged over all 100, the sampled probability is 0.25, matching the 25 units which did fail within 30 cycles.

**Contribution of the neighbor spread.** On seeds 42, 43 and 46 the neighbor spread is 2–10% cheaper than the constant, and no interval excludes zero. On seeds 44 and 45 it costs 2.8 and 1.7 times as much (the seed-44 interval excludes zero). Over the sweep on the ablation checkpoint it is cheaper in 16 of 30 settings. The failures on seeds 44 and 45 occur on units whose neighbors agreed. On seed 44 three units were predicted at about 34 cycles with $\sigma$ between 1.4 and 2.5, while their true RUL was 21–29. On seed 45 one unit was predicted at 15 with $\sigma=1.3$ and had 10 cycles left. Their 10 neighbors came from only 3–5 engines (the median query draws on 7–8). Thus unrestricted retrieval can count a few engines several times and repeat the mistake of the predictor with apparent certainty.

With at most one window per engine (Table III) no unit fails on any seed. The graph then costs 11.4–33.9% more than the tuned rule, and the interval excludes zero on every seed except 43. It costs more than unrestricted retrieval on seeds 42, 43 and 46, and less than the constant only on 43 and 46. This limit was chosen after seeing results on these test units, so it needs a fresh test.

A floor on the spread (the larger of the neighbor and constant values), also chosen afterwards, removes every failure but costs more on every seed than the per-engine limit or the constant alone. The constant also matters: from 5 to 40 cycles its cost on the ablation checkpoint ranges from \$1,615 to \$2,872.50, so it is fixed from validation residuals.

On the 10 near-failure units of the ablation checkpoint (true RUL ≤ 15), ATLAS acted urgently on 9 and the cascade on 10; the remaining unit (true RUL 14) was scheduled soon with a 4-cycle margin.

## Grounding, Confidence and Attribution Output

: TABLE IV. Spearman $r_s$ between a score and absolute error (100 test units; 95% bootstrap CI).

| Score | Ablation checkpoint | Seeds 42–46 |
|:--|:--|:--|
| $\mathcal C$, Eq. (4) | −0.51 \[−0.66, −0.33\] | −0.45 ± 0.04 |
| Neighbor spread only ($-\sigma$) | −0.51 \[−0.66, −0.33\] | −0.45 ± 0.04 |
| Similarity only ($\bar s$) | +0.47 \[0.28, 0.63\] | +0.42 ± 0.04 |
| Prediction only ($-\hat y$, no memory) | −0.45 \[−0.61, −0.26\] | −0.43 ± 0.04 |

Table IV shows that confidence falls as error rises, but the ranking it produces is that of neighbor spread alone. The predicted RUL ranks errors almost as well: the difference in $r_s$ is −0.06 (95% CI: −0.17 to 0.04), and the interval includes zero on every checkpoint. The similarity term is close to 1 for all units and on its own points in the wrong direction. The Gaussian intervals cover the true RUL for 63%, 85%, 87% and 91% of units at nominal 50%, 80%, 90% and 95%, so neither the score nor the intervals are calibrated. A split-conformal interval, $\hat y \pm q$ with $q=22.0$ cycles taken from the 20 held-out FD001 training engines, covers 85% of test units at nominal 90% (95% CI: 76.7 to 90.7; mean width 42.8 cycles). It falls short because calibration windows span whole capped lives while test windows end at truncation.

: TABLE V. One recommendation (test unit 32), chosen before looking at outcomes as the unit of median neighbor spread among the 32 that ATLAS sends to maintenance.

| Estimate | 29.0 cycles, $\sigma=4.2$ |
|:--|:--|
| Confidence | 17th highest of 100 units |
| Cited cases (3 of 10) | engine 90 at cycle 133 (RUL 21); engine 57 at cycle 108 (RUL 29); engine 43 at cycle 172 (RUL 35) |
| All 10 labels | 21 to 35 cycles, mean 27.3 |
| Top sensors | T24, Ps30 and Nc; occluding one raises the estimate by 29.2, 25.7 and 25.0 cycles |
| Expected cost | continue \$615 ($p_f=0.62$); soon \$55; now \$57.50; replace \$60 |
| Recommendation | schedule maintenance soon |
| True RUL (afterwards) | 21 cycles |

Table V displays the output which an operator receives. The software prints the raw score with a coarse label, which reads "Low" in this case (0.053) although the unit ranks 17th of 100, so a rank or a band is the better form of display. Its usefulness was not tested with users.

As shown in Table VI, attribution appears strong on C-MAPSS when it is tested with its own occlusion. Much of that advantage disappears under noise and channel swaps, and on the laptop domain the swapped top sensors move the output less often than random ones. The pump ranking holds under all three. We therefore call the output occlusion sensitivity, without a general claim of faithfulness.

: TABLE VI. Attribution test: percentage of test cases where perturbing the $k$ top-ranked sensors moves $\hat y$ more than perturbing random sensors, shown for $k=2$ and $k=3$.

| Domain | Occlusion | Noise | Channel swap |
|:--|:--|:--|:--|
| C-MAPSS | 90, 94 | 66, 75 | 54, 69 |
| Pump (simulated) | 82, 82 | 90, 86 | 94, 94 |
| Laptop | 73, 70 | 80, 67 | 35, 43 |
| Mobile | 69, 72 | 90, 76 | 90, 90 |
| Server | 73, 63 | 84, 86 | 91, 87 |

## Cross-Domain Retrieval Output

To test whether compute domains could share one memory, queries of one domain are encoded with a second domain's encoder and matched to its memory and labels. Each domain performs best with its own encoder and memory (RMSE 0.096 laptop, 0.030 mobile, 0.040 server); other pairings inflate error by 2.57–11.56 times. Part of this is built in, since the domain labels are different stress composites, so the result supports keeping the memory partitioned and no more.

## System Performance

For each C-MAPSS request on CPU only (mean over 100 trials; the end-to-end benchmark requests $k=5$ neighbors, not the 10 used for results), the world model takes 0.63 ms, pgvector retrieval 1.18 ms ($k=10$, 17,737 vectors; stored C-MAPSS records are full 30-cycle windows only), Machine DNA lookup 0.96 ms, occlusion attribution 10.40 ms (14 passes) and Monte Carlo simulation 1.60 ms (1,000 rollouts). The complete process takes 21.78 ms. Occlusion dominates, and the 7 ms beyond the 14.8 ms sum of the stages is overhead, mostly checkouts from two database connection pools. Throughput peaked at 49 requests/s for context and 17.4 requests/s for full decisions, with no errors, at about 282 MB of process memory.

## Development Defects and Guards

The defect log is a record of practice, not a controlled study. Nearly all logged defects gave a plausible result computed by the wrong method. The register holds 13 defects and 2 near-misses, for example: a ReLU output head which zeroed RUL for some initializations (found by a multi-seed diagnostic); cosine distance used as similarity, which inverted confidence (near-identical-neighbor test); an alphabetical tie-break which favored inaction (tie-break order test); and path traversal in static file serving (traversal-payload tests). Outside the register we found scoring of all windows instead of the last per unit (baseline RMSE 48.8 instead of 15.4), a manuscript describing a safety override which the code does not have, live compute windows fed to their models in alphabetical rather than training column order, and a C-MAPSS retraining gate scored on differently scaled data from what the served model receives.

# Limitations and Future Work

The present study uses only FD001, so it is not known whether the threshold-rule comparison holds with several operating conditions (FD002–FD004). All run-to-failure data are simulated and compute telemetry is synthetic. Costs, lead times and urgency multipliers are illustrative. ATLAS decides for one unit at a time and does not schedule crews or downtime shared between units. No comparison was made against a single model conditioned on the domain. Confidence is not compared with dropout or ensembles, and the conformal interval exists for C-MAPSS only. There is no hard safety override, the domain encoders have one seed each and the agent's grounding checks verify structure, not the truth of free text; human approval is the final barrier. Future work will include an uncertainty which cannot collapse when neighbors agree, fresh tests of the per-engine limit and the spread floor on FD002–FD004, and real cost, lead-time and run-to-failure data.

# Conclusion

ATLAS turns a RUL estimate into cited cases, a confidence rank and a costed recommendation. Testing showed that the lead-time failures of the neighbor spread depend on unrestricted retrieval, that the spread does not consistently beat a constant and that a tuned threshold rule is cheaper on every seed.

# Code and Data Availability {.unnumbered}

C-MAPSS is publicly available [1]. The ATLAS code and result files are available under the Apache-2.0 license at <https://github.com/YMP7/Predictive-Maintenance-AI>. The retrained checkpoints are available from the authors on request.

# Acknowledgment {.unnumbered}

We sincerely thank the Director, Principal and HOD of CSE-AIML, MLR Institute of Technology, for their support.

# References {.unnumbered}

[1] A. Saxena, K. Goebel, D. Simon, and N. Eklund, "Damage propagation modeling for aircraft engine run-to-failure simulation," in *Proc. Int. Conf. Prognostics and Health Management*, 2008.

[2] S. Zheng, K. Ristovski, A. Farahat, and C. Gupta, "Long short-term memory network for remaining useful life estimation," in *Proc. IEEE ICPHM*, 2017, pp. 88–95.

[3] X. Li, Q. Ding, and J.-Q. Sun, "Remaining useful life estimation in prognostics using deep convolution neural networks," *Reliab. Eng. Syst. Saf.*, vol. 172, pp. 1–11, 2018, doi:10.1016/j.ress.2017.11.021.

[4] Z. Chen, M. Wu, R. Zhao, F. Guretno, R. Yan, and X. Li, "Machine remaining useful life prediction via an attention-based deep learning approach," *IEEE Trans. Ind. Electron.*, vol. 68, no. 3, pp. 2521–2531, 2021.

[5] M. Dida, A. Cheriet, and M. Belhadj, "Remaining useful life prediction using attention-LSTM neural network of aircraft engines," *Int. J. Prognostics and Health Management*, vol. 16, no. 2, 2025, doi:10.36001/ijphm.2025.v16i2.4274.

[6] K. T. P. Nguyen and K. Medjaher, "A new dynamic predictive maintenance framework using deep learning for failure prognostics," *Reliab. Eng. Syst. Saf.*, vol. 188, pp. 251–262, 2019, doi:10.1016/j.ress.2019.03.018.

[7] M. Mitici, I. de Pater, A. Barros, and Z. Zeng, "Dynamic predictive maintenance for multiple components using data-driven probabilistic RUL prognostics: The case of turbofan engines," *Reliab. Eng. Syst. Saf.*, vol. 234, art. 109199, 2023, doi:10.1016/j.ress.2023.109199.

[8] J. Lee and M. Mitici, "Deep reinforcement learning for predictive aircraft maintenance using probabilistic remaining-useful-life prognostics," *Reliab. Eng. Syst. Saf.*, vol. 230, art. 108908, 2023, doi:10.1016/j.ress.2022.108908.

[9] I. de Pater, A. Reijns, and M. Mitici, "Alarm-based predictive maintenance scheduling for aircraft engines with imperfect remaining useful life prognostics," *Reliab. Eng. Syst. Saf.*, vol. 221, art. 108341, 2022, doi:10.1016/j.ress.2022.108341.

[10] H. Özcan, "Interpretable ensemble remaining useful life prediction enables dynamic maintenance scheduling for aircraft engines," *Sci. Rep.*, vol. 15, art. 39795, 2025, doi:10.1038/s41598-025-23473-2.

[11] Q. Ma, M. Zhang, Y. Xu, J. Song, and T. Zhang, "Remaining useful life estimation for turbofan engine with transformer-based deep architecture," in *Proc. Int. Conf. Automation and Computing (ICAC)*, 2021, doi:10.23919/ICAC50006.2021.9594150.

[12] D. Bahdanau, K. Cho, and Y. Bengio, "Neural machine translation by jointly learning to align and translate," in *Proc. ICLR*, 2015.

[13] L. Cummins, A. Sommers, S. B. Ramezani, S. Mittal, J. Jabour, M. Seale, and S. Rahimi, "Explainable predictive maintenance: A survey of current methods, challenges and opportunities," *IEEE Access*, vol. 12, pp. 57574–57602, 2024, doi:10.1109/ACCESS.2024.3391130.

[14] K. Kobayashi and S. B. Alam, "Explainable, interpretable and trustworthy AI for intelligent digital twin: Case study on remaining useful life," arXiv:2301.06676, 2023.

[15] M. D. Zeiler and R. Fergus, "Visualizing and understanding convolutional networks," in *Proc. ECCV*, 2014.

[16] S. M. Lundberg and S.-I. Lee, "A unified approach to interpreting model predictions," in *Proc. NeurIPS*, 2017.

[17] Y. Gal and Z. Ghahramani, "Dropout as a Bayesian approximation: Representing model uncertainty in deep learning," in *Proc. ICML*, PMLR vol. 48, 2016, pp. 1050–1059.

[18] T. Wang, J. Yu, D. Siegel, and J. Lee, "A similarity-based prognostics approach for remaining useful life estimation of engineered systems," in *Proc. Int. Conf. PHM*, 2008.

[19] P. Lewis *et al.*, "Retrieval-augmented generation for knowledge-intensive NLP tasks," in *Proc. NeurIPS*, 2020.

[20] M. Marseguerra and E. Zio, "Optimizing maintenance and repair policies via a combination of genetic algorithms and Monte Carlo simulation," *Reliab. Eng. Syst. Saf.*, vol. 68, no. 1, pp. 69–83, 2000, doi:10.1016/S0951-8320(00)00007-7.

[21] M. Joseph and V. Lalwani, "LAMA-Net: Unsupervised domain adaptation via latent alignment and manifold learning for RUL prediction," arXiv:2208.08388, 2022.

[22] A. Gretton, K. M. Borgwardt, M. J. Rasch, B. Schölkopf, and A. Smola, "A kernel two-sample test," *J. Mach. Learn. Res.*, vol. 13, pp. 723–773, 2012.

[23] S. J. Pan, I. W. Tsang, J. T. Kwok, and Q. Yang, "Domain adaptation via transfer component analysis," *IEEE Trans. Neural Netw.*, vol. 22, no. 2, pp. 199–210, 2011.

[24] B. Veloso, R. P. Ribeiro, J. Gama, and P. M. Pereira, "The MetroPT dataset for predictive maintenance," *Sci. Data*, vol. 9, art. 764, 2022, doi:10.1038/s41597-022-01877-3.
