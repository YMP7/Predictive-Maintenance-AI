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
***Abstract*—A remaining-useful-life (RUL) estimate does not tell an operator what to do or why to believe it. ATLAS is a predictive-maintenance platform that adds both to a RUL predictor. It retrieves labeled run-to-failure cases that resemble the machine at hand, cites them, takes the spread of their labels as uncertainty and ranks four maintenance actions by simulated cost. We tested the parts one at a time on NASA C-MAPSS FD001, which is itself simulated, with illustrative costs. Several did not reliably beat a simpler alternative. Across five training seeds the decision graph costs from 4% less to 175% more than a threshold rule tuned on held-out engines, and no interval favors it. Replacing the neighbor spread with one constant set from validation residuals raises cost significantly on three seeds, and removes the lead-time failures on the other two, where neighbors agreed closely on a wrong value. The intervals built from that spread are too narrow, covering 78% of units at nominal 90%. The retrieval-based confidence score ranks errors about as well as the predicted RUL itself. Gradient boosting on window statistics predicts more accurately than our attention LSTM (RMSE 14.18 against 15.22). Sensor rankings from occlusion lose much of their advantage on C-MAPSS when tested with noise or channel swaps instead. We also list the development defects we had to guard against.**

***Index Terms*—predictive maintenance, remaining useful life, explainable AI, decision support, maintenance cost, industrial IoT.**
:::

# Introduction

Unplanned equipment failure is costly, and many predictive-maintenance (PdM) systems stop at an RUL estimate or a threshold alarm. That leaves the operator to decide whether to trust the estimate and what to do about it, given its uncertainty and the cost of acting too early or too late. RUL work on benchmarks such as NASA C-MAPSS [1] mostly pursues point accuracy [2]–[5]. A second line of work plans maintenance from prognostics [6]–[10]. ATLAS joins the two and lets an operator check the historical cases behind an estimate.

One architecture predicts RUL, grounds each prediction in labeled historical cases and ranks maintenance actions by simulated expected cost. Machines connect through adapters, and each domain has its own encoder weights and memory. RUL and maintenance decisions exist only for assets with run-to-failure data (C-MAPSS and a simulated pump). We used the integrated system to test what each part is worth, and found the following:

1. The label spread of retrieved neighbors is a fragile uncertainty for decisions. It is cheaper than a constant spread on three training seeds and causes lead-time failures on the other two, where neighbors agree on a value that is too high.
2. The Monte Carlo decision graph does not reliably beat a threshold rule tuned on the same predictions. At the main cost setting it is slightly cheaper on two seeds, slightly costlier on one and far costlier on two.
3. A confidence score built from retrieval ranks errors about as well as the predicted RUL, and its similarity term does not help.
4. A deletion test that reuses the attribution method's own perturbation can overstate how well a sensor ranking holds.
5. Nearly all defects logged while building the pipeline produced plausible numbers by the wrong method. We list examples with the guard for each.

We do not claim state-of-the-art RUL accuracy, a cost advantage over a tuned threshold rule or validation on real run-to-failure data. C-MAPSS is simulated [1], and so is our pump data.

# Literature Review

**RUL prediction.** C-MAPSS [1] is the standard turbofan benchmark and defines the asymmetric prognostics and health management (PHM) score. On its FD001 subset a long short-term memory (LSTM) network reports a root-mean-square error (RMSE) of 16.14 [2]. A later convolutional network reports 12.61 [3] and an attention LSTM 12.33 [5]. Attention-based deep models are a common design [4], and transformers have been applied to the newer N-CMAPSS data [11]. Our predictor is a plain LSTM with additive attention [12]; this paper studies the steps that follow it.

**Decisions from prognostics.** Mitici *et al.* [7] estimate a RUL distribution with a convolutional network and Monte Carlo dropout, optimize replacement times for one or several engines and report 53% lower cost than time-based maintenance. Lee and Mitici [8] give such a distribution to a deep reinforcement learning policy and report 29.3% lower total cost than replacing at the mean estimated RUL. Nguyen and Medjaher [6] turn LSTM prognostics into failure probabilities over several horizons, de Pater *et al.* [9] schedule an engine fleet from alarms on imperfect prognostics, and Özcan [10] couples interpretable ensemble prediction with maintenance scheduling. As a planner ATLAS is simpler than these: it picks one of four actions for one unit, from a Gaussian whose spread comes from retrieved cases.

**Explanation.** Cummins *et al.* [13] note that explanation quality in PdM lacks standard evaluation, and Kobayashi and Alam [14] use attribution to build trust in a digital twin for RUL. We attribute by occlusion [15], which is cheaper than SHAP [16] and also model-agnostic.

**Uncertainty and memory.** Monte Carlo dropout [17] is a standard way to get predictive uncertainty; ATLAS uses the label spread of retrieved cases, and we do not compare the two. Retrieving similar trajectories is the basis of similarity-based prognostics [18], and retrieval-augmented models keep knowledge in an external store [19]. Monte Carlo simulation is an established way to compare maintenance policies under uncertain lifetimes [20].

**Cross-domain transfer.** LAMA-Net [21] aligns latent representations across C-MAPSS subsets with maximum mean discrepancy [22], and transfer component analysis [23] learns domain-invariant features. ATLAS does no adaptation; it partitions memory by domain. MetroPT [24] is a planned real-data target.

# Methodology and Architecture

Figure 1 shows the architecture. Data flows from a machine through its adapter to the world model, the memory, the explanation engine, the simulation and the decision graph, with an optional agent safety gate at the end and a learning engine that retrains the world model offline.

![**Fig. 1.** ATLAS architecture. The world model yields a 32-d state and a RUL estimate; memory and occlusion attribution ground the estimate; Monte Carlo simulation and the decision graph rank maintenance actions. The language-model agent can raise work orders only through the safety gate, and every order awaits human approval.](figure1.png){width=3.2in}

## Adapter Layer and Canonical Features

Each machine is reached through an adapter that returns a normalized reading: domain, machine id, timestamp, health index in \[0,1\], features, raw channels and an optional RUL label. Only adapters contain domain-specific code. Adapters exist for C-MAPSS (14 informative sensors), laptop, Android mobile, server and Modbus TCP, including a motor pump whose simulator can run to failure. A conformance suite checks every adapter. For C-MAPSS the health index is computed from the RUL label, $1-\min(\mathrm{RUL},125)/125$, so it is used only for display and enters no reported result.

## World Model

A window of $L=30$ steps with $D$ features passes through a two-layer LSTM (hidden size 64) giving $h_1,\dots,h_L$. Additive attention [12] computes

$$\begin{gathered} a_t = v_a^{\top}\tanh(W_a h_t + b_a),\\ \alpha_t=\frac{\exp(a_t)}{\sum_{j=1}^{L}\exp(a_j)},\qquad c=\sum_{t=1}^{L}\alpha_t h_t, \end{gathered} \qquad (1)$$

and linear layers give the 32-dimensional state and the RUL estimate, clamped at zero:

$$z = W_z c + b_z \in \mathbb{R}^{32},\qquad \hat{y} = \max\!\big(0,\; w^{\top} z + b\big). \qquad (2)$$

RUL targets are clipped at 125 cycles. Training uses mean-squared error with Adam, a unit-level 80/20 split, early stopping and a single evaluation on the official test set using the last window of each test unit.

## Adaptive Machine Knowledge Base (AMKB)

Experiences are stored in a pgvector index with domain, machine id, cycle, the 32-d state, the ground-truth RUL label and, separately, the model's predicted RUL. For a query state $z_q$ the cosine distance to a stored $z_i$ is

$$d(z_q,z_i)=1-\frac{z_q\cdot z_i}{\lVert z_q\rVert_2\,\lVert z_i\rVert_2}. \qquad (3)$$

The $k=10$ nearest labeled neighbors are retrieved by default, excluding the query's own record. An explanation may cite only experiences with ground-truth labels, never the model's own predictions. Retrieval is partitioned by domain. In the FD001 experiments the memory holds the 20,631 windows of the 100 training engines and the queries are the last windows of the 100 test engines, so no test engine can retrieve its own history. Neighbor labels are clipped at 125 cycles, like the training targets and the simulated samples. A 16-d per-unit fingerprint of degradation slopes (Machine DNA) also supports similarity search between units; no reported result uses it.

## Explainability

Let $d_1,\dots,d_k$ be the cosine distances to the retrieved neighbors, $\bar s=\frac1k\sum_i 1/(1+d_i)$ their mean similarity and $\sigma^2$ the variance of their RUL labels. Confidence is

$$\mathcal{C}=\bar s\cdot\frac{1}{1+\sigma^{2}}. \qquad (4)$$

Because $\sigma^2$ is in cycles^2^ (the median $\sigma$ on the test set is 10.3 cycles), $\mathcal C$ is small (mean 0.053) and in effect a decreasing function of neighbor spread. It is a ranking score, not a probability. Attribution occludes one sensor channel over the whole window and ranks channels by the change in $\hat y$. A C-MAPSS channel is set to 0, its training minimum after min-max scaling; other domains use the training population mean. Explanation text is filled from a template.

## Monte Carlo Simulation and Decision Graph

Given $\hat y$ and $\sigma^2$, the simulator draws $M=1000$ samples $y^{(m)}\sim\mathcal N(\hat y,\sigma^2)$ clipped to $[0,125]$. Four actions $a\in\mathcal A$ are evaluated (continue, schedule soon, schedule now, replace immediately) with lead times $\tau(a)=30,10,3,0$ cycles. The sample cost is

$$C(y,a)=\begin{cases}C_{f}, & y\le\tau(a)\\ 0, & y>\tau(a),\ a=\text{continue}\\ C_{b}+C_{d}\,u(a), & \text{otherwise}\end{cases} \qquad (5)$$

with $C_f=\$1000$, $C_b=\$50$, $C_d=\$5$ and urgency multiplier $u(a)\in\{1,1.5,2\}$ for soon, now and replace. These values and the lead times are our own illustrations, not taken from a maintenance source. Expected cost, failure probability and cost dispersion are

$$\begin{gathered} \mathbb E[C(a)]=\tfrac1M\sum_m C(y^{(m)},a),\\ p_f(a)=\tfrac1M\sum_m \mathbb I\big(y^{(m)}\le\tau(a)\big),\\ \sigma_C(a)=\sqrt{\tfrac1M\sum_m\big(C(y^{(m)},a)-\mathbb E[C(a)]\big)^2}, \end{gathered} \qquad (6)$$

and the recommendation is the lexicographic minimum

$$a^{*}=\arg\min_{a\in\mathcal A}\big(\mathbb E[C(a)],\,p_f(a),\,\sigma_C(a),\,\mathrm{name}(a)\big), \qquad (7)$$

so a cost tie favors the action less likely to fail. There is no separate hard safety override: Eq. (7) alone produces every recommendation.

## Learning Engine and Agent Safety Gate

Retraining is batch and seeded. A candidate is promoted only if its validation RMSE is within 3% of the best model ever promoted, so the tolerance cannot compound across runs. In 24 gated runs across five domains (three epochs each, on copies of the shipped checkpoints), 14 candidates were promoted and 10 rejected. A language-model assistant can propose work orders only through a structured tool. For High and Critical urgency, which the assistant itself chooses, the tool also requires a recent matching alert and an allowed action for the fault type. Every order needs role-checked human approval, and the agent cannot actuate a machine. Inferences, decisions, promotions and work orders are written to an append-only, hash-chained audit log.

# Experimental Setup

**Data.** FD001 has 100 training and 100 test engines, one operating condition and one fault mode [1]. A simulated motor-pump wear model generates run-to-failure data on six channels (temperature, vibration, current, speed, pressure, power factor): 100 training units (80/20 split by unit) and 50 held-out units cut at a random cycle, evaluated on the last 30-cycle window with truth capped at 125. Laptop, mobile and server results also use synthetic data only. Live adapters run on a laptop and an Android phone, but no reported number uses their data. For each of these three compute domains a seeded generator produces 1,250 windows of 30 steps × 5 channels; the first 1,000 form the memory and the last 250 the queries. Each compute domain's encoder is pretrained on its own data by next-step prediction together with stress-score regression. On these domains $\hat y$ is therefore a stress score and Eqs. (5)–(7) do not apply, although the software still computes an action there. The retrieval label is a stress composite in \[0,1\] (for the laptop, $0.7\,\mathrm{cpu}+0.3\,\mathrm{mem}$), not a time to failure.

**Metrics.** We report RMSE and the asymmetric PHM score [1],

$$S=\sum_{e_i<0}\big(e^{-e_i/13}-1\big)+\sum_{e_i\ge0}\big(e^{e_i/10}-1\big),\quad e_i=\hat y_i-y_i. \qquad (8)$$

Confidence is judged by the Spearman correlation $r_s$ between $\mathcal C$ and $|\hat y-y|$ with a 95% bootstrap confidence interval (CI, 2,000 resamples), and by the coverage of central intervals of $\mathcal N(\hat y,\sigma^2)$. The error inflation of cross-domain retrieval is $\mathrm{RMSE}_{\mathrm{cross}}/\mathrm{RMSE}_{\mathrm{within}}$, predicting each query as the mean label of its 5 nearest latent neighbors.

**Attribution test.** We perturb the $k$ top-ranked sensors and, separately, $k$ random sensors (mean of 20 sets), and count the test cases where the top-ranked set moves $\hat y$ more. Three perturbations are used: the occlusion that produced the ranking; Gaussian noise with the channel's standard deviation (20 draws); and replacement by the same channel of another case's window (20 donors).

**Simple predictors.** Ridge regression (penalty 1) and gradient boosting (scikit-learn defaults) are fitted to the mean, last value and slope of each sensor over the window, on the same unit splits as the LSTM.

**Decision baselines.** (i) A fixed rule replaces when $\hat y<30$ and otherwise continues. (ii) A cascade replaces below 30 and schedules soon below 60. (iii) A tuned rule has three thresholds (replace < schedule now < schedule soon) from $\{0,5,\dots,100\}$, chosen to minimize mean cost on the checkpoint's 20 held-out validation engines, so no test outcome is used. (iv) To isolate the retrieved spread, we run the decision graph with one $\sigma$ for all units, equal to the RMSE of the checkpoint on its validation engines (11.2–13.4 cycles). All policies are charged by Eq. (5) against the true test RUL. A second charge adds discarded life, $C_\ell\,(y-\tau(a))$ per executed maintenance with $C_\ell=\$0.40$ per cycle, and "life-aware" denotes the decision graph with that charge inside its expected cost. A sweep covers $C_f\in\{250,500,1000,2000,4000\}$, $\tau(\text{continue})\in\{15,20,30\}$ and $C_\ell\in\{0,0.4\}$, re-optimizing each policy that can be. Savings carry a paired bootstrap 95% CI.

**Protocol.** Training seeds 42–46 each fix their own unit split; accuracy is reported as mean ± standard deviation over them. The single-checkpoint ablations use the seed-46 model (RMSE 15.42, PHM 394.7). Retraining with seed 46 reproduces that model exactly, so it is not an independent replicate of the ablation results. All runs are CPU-only (10 cores, PyTorch).

# Results and Discussion

## RUL Prediction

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

Table I gives test-set accuracy. Attention lowers the variation of the PHM score across seeds (coefficient of variation 5.8% against 19.6%). Our LSTM has a lower RMSE than [2] but a higher PHM score. The newer published models [3], [5] are clearly better, and so is gradient boosting on 42 window statistics, at a fraction of the effort. We keep the LSTM because the memory needs its 32-d state; we have not tested whether another encoder would retrieve better neighbors. The pump figure measures fit to our own simulator, not to real pumps.

## Decision Value

: TABLE II. Decision policies on 100 FD001 test units (ablation checkpoint). Actions: continue/soon/now/replace; Fail.: lead-time failures; Disc.: remaining-life cycles discarded by executed maintenance; costs in \$ by Eq. (5) and with the discarded-life charge added.

| Policy | Actions | Fail. | Disc. | Cost | + life |
|:--|:--|:--|:--|:--|:--|
| Fixed (< 30) | 76/0/0/24 | 2 | 424 | 3,440 | 3,610 |
| Cascade (30/60) | 65/11/0/24 | 0 | 845 | 2,045 | 2,383 |
| Tuned (10/20/45) | 70/17/8/5 | 0 | 470 | 1,695 | 1,883 |
| ATLAS, neighbor $\sigma$ | 71/14/13/2 | 0 | 437 | 1,637.50 | 1,812.30 |
| ATLAS, constant $\sigma$ | 66/2/5/27 | 0 | 870 | 2,017.50 | 2,365.50 |

: TABLE III. Cost in \$ by Eq. (5) on each training seed, with lead-time failures in parentheses where any occur.

| Seed | Fixed | Cascade | Tuned | Neighbor $\sigma$ | Constant $\sigma$ |
|:--|:--|:--|:--|:--|:--|
| 42 | 2,560 (1) | 2,055 | 1,580 | 1,610 | 1,955 |
| 43 | 6,260 (5) | 2,085 | 1,580 | 1,522.50 | 1,895 |
| 44 | 7,200 (6) | 2,025 | 1,585 | 4,360 (3) | 1,777.50 |
| 45 | 9,080 (8) | 2,015 | 1,635 | 2,522.50 (1) | 1,842.50 |
| 46 | 3,440 (2) | 2,045 | 1,695 | 1,637.50 | 2,017.50 |

**Against threshold rules.** In Table II the fixed rule pays for 24 replacements at \$60 and for two units it continued at true RUL 28 and 29, at \$1,000 each, so the 52% saving of ATLAS against it rests on two units. Against the tuned rule ATLAS costs 3.4% less (95% CI: 0.4% more to 10.9% less), or 3.8% less once discarded life is charged (95% CI: 0.9% more to 12.0% less). Table III shows that this does not hold across seeds. ATLAS saves 37–76% against the fixed rule, but against the tuned rule it ranges from 3.6% less (seed 43) to 175% more (seed 44). No interval favors it, and on seed 42, where it costs 1.9% more, the interval excludes zero. Against the cascade it saves 20–27% on seeds 42, 43 and 46 and costs 115% and 25% more on seeds 44 and 45. Over the 30 sweep settings on the ablation checkpoint it beats the tuned rule in 21, the fixed rule in 19 and the cascade in 26. Where failure is expensive ($C_f\geq2000$ and $\tau(\text{continue})\geq20$, eight settings with both values of $C_\ell$) it ranges from 10% less to 9% more than the tuned rule.

The two policies need different labeled data. The tuned rule needs a predictor trained on run-to-failure trajectories, plus held-out labeled engines on which to fit its thresholds. The decision graph fits no threshold and takes stated costs and lead times, but it needs run-to-failure trajectories both to train its predictor and to fill the memory that supplies $\sigma$.

**Life-aware cost.** Re-optimizing the decision graph with the discarded-life charge inside its expected cost changes no decision on the ablation checkpoint. The sampled probability of failing within 30 cycles averages 0.24 over all 100 units, close to the 25 units that did fail within 30 cycles.

**Effect of the neighbor spread.** On seeds 42, 43 and 46 the neighbor spread is 18–20% cheaper than the constant, and each interval excludes zero. On seeds 44 and 45 it costs 2.5 and 1.4 times as much (neither interval excludes zero). Over the sweep on the ablation checkpoint it is cheaper in 22 of 30 settings. The failures on seeds 44 and 45 are units whose neighbors agreed. On seed 44 three units were predicted at about 34 cycles with $\sigma$ between 1.4 and 2.5, and their true RUL was 21–29. On seed 45 one unit was predicted at 15 with $\sigma=1.3$ and had 10 cycles left. Retrieval in the predictor's own latent space can repeat the predictor's mistake with apparent certainty.

A floor on the estimate does not repair this: ATLAS already never continues a unit predicted below 30 cycles, so such a rule changes no action on any checkpoint. A floor on the spread, taking the larger of the neighbor and constant values, does remove every failure, but it then costs the same as the constant alone on all five seeds. We chose it after seeing these results. The choice of constant also affects cost. Between 5 and 40 cycles its cost on the ablation checkpoint ranges from \$1,615 to \$2,872.50, which is why we fix it from validation residuals and not from test outcomes.

On the 10 near-failure units of the ablation checkpoint (true RUL ≤ 15), ATLAS acted urgently on 9 and the cascade on 10; the remaining unit (true RUL 14) was scheduled soon with a 4-cycle margin.

## Grounding, Confidence and Attribution

: TABLE IV. Spearman $r_s$ between a score and absolute error (100 test units; 95% bootstrap CI).

| Score | Ablation checkpoint | Seeds 42–46 |
|:--|:--|:--|
| $\mathcal C$, Eq. (4) | −0.43 \[−0.58, −0.25\] | −0.37 ± 0.04 |
| Neighbor spread only ($-\sigma$) | −0.43 \[−0.58, −0.25\] | −0.37 ± 0.04 |
| Similarity only ($\bar s$) | +0.47 \[0.28, 0.63\] | +0.42 ± 0.04 |
| Prediction only ($-\hat y$, no memory) | −0.45 \[−0.61, −0.26\] | −0.43 ± 0.04 |

Table IV shows that confidence falls as error rises, but its ranking is that of neighbor spread alone. The predicted RUL ranks errors at least as well: the difference in $r_s$ is +0.02 (95% CI: −0.14 to 0.19), and the interval includes zero on every checkpoint. The similarity term is close to 1 for all units and on its own points the wrong way. The Gaussian intervals cover the true RUL for 41%, 71%, 78% and 85% of units at nominal 50%, 80%, 90% and 95%. They are too narrow, and neither the score nor the intervals are calibrated. A split-conformal interval, $\hat y \pm q$ with $q=22.0$ cycles taken from the 20 held-out FD001 training engines, covers 85% of test units at nominal 90% (95% CI: 76.7 to 90.7; mean width 42.8 cycles). It falls short because calibration windows span whole capped lives while test windows end at truncation.

: TABLE V. One recommendation (test unit 93), chosen before looking at outcomes as the unit of median neighbor spread among the 29 that ATLAS sends to maintenance.

| Estimate | 23.7 cycles, $\sigma=3.6$ |
|:--|:--|
| Confidence | 20th highest of 100 units |
| Cited cases (3 of 10) | engine 91 at cycle 115 (RUL 20); engine 49 at cycle 193 (RUL 22); engine 62 at cycle 161 (RUL 19) |
| All 10 labels | 19 to 28 cycles, mean 23.4 |
| Top sensors | Ps30, T24 and BPR; occluding one raises the estimate by 38.7, 35.6 and 23.6 cycles |
| Expected cost | continue \$950 ($p_f=0.95$); soon \$55; now \$57.50; replace \$60 |
| Recommendation | schedule maintenance soon |
| True RUL (afterwards) | 20 cycles |

Table V shows what an operator receives. The software prints the raw score with a coarse label, which reads "Low" here (0.072) although the unit ranks 20th of 100, so a rank or band is the better display. Every explanation cites labeled cases by construction. That is not evidence that the explanation is useful, and we ran no user study.

: TABLE VI. Attribution test: percentage of test cases where perturbing the $k$ top-ranked sensors moves $\hat y$ more than perturbing random sensors, shown for $k=2$ and $k=3$.

| Domain | Occlusion | Noise | Channel swap |
|:--|:--|:--|:--|
| C-MAPSS | 90, 94 | 66, 75 | 54, 69 |
| Pump (simulated) | 82, 82 | 90, 86 | 94, 94 |
| Laptop | 73, 70 | 80, 67 | 35, 43 |
| Mobile | 69, 72 | 90, 76 | 90, 90 |
| Server | 73, 63 | 84, 86 | 91, 87 |

Attribution looks strong on C-MAPSS when tested with its own occlusion (Table VI). Much of that advantage disappears under noise and channel swaps, and on the laptop domain the swapped top sensors move the output less often than random ones. The pump ranking holds under all three. We therefore describe the output as occlusion sensitivity and make no general claim that it is faithful to the model.

## Cross-Domain Retrieval Diagnostic

To ask whether compute domains could share one memory, we encode the queries of one with a second one's encoder and match them to that domain's memory and labels. Within this $3\times3$ matrix each domain does best with its own encoder and memory (RMSE 0.096 laptop, 0.030 mobile, 0.040 server). The other pairings inflate error 2.57–11.56 times, worst for mobile queries on the laptop encoder. Part of this is built in, because the domains' labels are different stress composites. The result supports keeping memory partitioned; it does not show that the representations themselves differ.

## System Performance

Per C-MAPSS request on CPU only (mean over 100 trials, $k=5$), the world model takes 0.63 ms, pgvector retrieval 1.18 ms ($k=10$, 17,737 vectors), Machine DNA lookup 0.96 ms, occlusion attribution 10.40 ms (14 passes) and Monte Carlo 1.60 ms (1,000 rollouts). End to end takes 21.78 ms. Occlusion attribution dominates, and the 7 ms beyond the 14.8 ms sum of the stages is overhead, mostly checkouts from two database connection pools. Throughput peaked at 49 requests/s for context and 17.4 requests/s for full decisions, with no errors, at about 282 MB of process memory.

## Development Defects and Guards

We logged defects as we found them; this is a record of practice, not a controlled study. Nearly all gave a plausible result computed by the wrong method. The register holds 13 defects and 2 near-misses. Six examples, each with its guard, are: a ReLU output head that zeroed RUL for some initializations (a one-off multi-seed diagnostic); cosine distance used as similarity, which inverted confidence (a near-identical-neighbor test); an alphabetical tie-break that favored inaction (a tie-break order test); cross-domain distances that tracked padded dimensions (a transfer-study unit test); a live API that used untrained fallback encoders (a trained flag and test); and path traversal in static file serving (traversal-payload tests). Outside the register we found scoring of all windows instead of the last per unit (baseline RMSE 48.8 instead of 15.4), mixed clipped and raw RUL scales, and retrieval returning the query itself. Later we found that the manuscript described a safety override the code lacks, that live laptop, phone and server windows reached their models in alphabetical rather than training column order, and that C-MAPSS retraining scored its gate on differently scaled data from what the served model receives. The evaluation had also taken neighbor variance over unclipped labels while training, sampling and the live memory used clipped ones, which doubled the median $\sigma$. The live phone bridge added five: current in µA read as mA; the string "UNPLUGGED" read as charging; placeholder values from a failed read shown as live; a name query that returned the uncalibrated accelerometer; and serialized phone calls that queued past the timeout and fell back to simulation without notice. The queueing fix was checked only on the device.

# Limitations and Threats to Validity

Results are reported for FD001 only, so the paper does not show whether the threshold-rule comparison holds with several operating conditions (FD002–FD004). All run-to-failure data are simulated and compute telemetry is synthetic. Costs, lead times and urgency multipliers are illustrative. ATLAS decides one unit at a time and does not schedule crews or downtime shared between units. Domains share code and architecture but not weights, and we did not compare against a single model conditioned on the domain. Confidence is not compared with Monte Carlo dropout or ensembles, and the conformal interval exists for C-MAPSS only. There is no hard safety override, the domain encoders have one seed each and the agent's grounding checks structure, not the truth of free text; human approval is the final barrier.

# Conclusion and Future Work

ATLAS turns a RUL estimate into cited cases, a confidence rank and a costed recommendation. When we tested the parts one at a time, several did not reliably beat a simpler alternative. The retrieved cases give an operator something to check, although we have not tested whether that helps anyone. Their label spread is a weak basis for decisions on its own: when neighbors agree on a wrong value, the policy leaves a failing unit running, and its intervals are too narrow. The graph has no reliable advantage over a tuned threshold rule, and a simpler regressor predicts better than our LSTM. Next we plan an uncertainty that is calibrated and cannot collapse when neighbors agree, a pre-specified comparison on FD002–FD004, and real cost, lead-time and run-to-failure data.

# Code and Data Availability {.unnumbered}

C-MAPSS is publicly available [1]. The ATLAS code and result files are available under the Apache-2.0 license at <https://github.com/YMP7/Predictive-Maintenance-AI>. The retrained checkpoints are available from the authors on request.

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
