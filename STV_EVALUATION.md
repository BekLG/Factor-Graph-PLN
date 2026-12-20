# STV accuracy and calibration of factor graph PLN

**Confidence-aware rows and the merge of repeated sentences decrease the error of the benchmark mapping by about half.** On 1,203 simulated problems, `STV.compile` in mode Jeffreys decreased the mean absolute error (MAE) of VE.run from **0.0711 to 0.0340**. The paired gain was **0.0371** [0.0325, 0.0418]. Under BP.run, the MAE decreased from **0.0784 to 0.0376**, a gain of **0.0408** [0.0356, 0.0461]. Every graph family had a gain under both solvers.

`STV.interval` at z = 1.96 covered the true marginal in **94.1%** of 9,018 (problem, variable) pairs. The mean logit z² was **1.179**, and a calibrated interval gives 1. Both decision rules passed. These results cover **1,323 problems** in six families and 10,584 pipeline runs in PeTTa. See the [summary](results/stv/summary.csv) and the [records for each problem](results/stv/raw.jsonl.gz).

The benchmark mapping is the mapping of [tests/benchmark.py](tests/benchmark.py): one factor for each sentence with t = s. It does not use the confidence c. `STV.compile` first merges the sentences on one term with PLN revision. Then mode Jeffreys uses t = c·s + (1 − c)·0.5 for each row.

## Results

Each row compares the two mappings on the same problems. The MAE values are means over problems. The gain is MAE(benchmark mapping) − MAE(STV.compile), so a positive gain shows a smaller error for STV. Brackets show paired 95% bootstrap intervals.

| Solver | Problems used | MAE, benchmark mapping | MAE, STV.compile | Gain [95% CI] | Gain, missing p = 0.5 | Missing problems, benchmark / STV |
|---|---:|---:|---:|---|---|---:|
| VE.run | 1,187 of 1,203 | 0.0711 | 0.0340 | 0.0371 [0.0325, 0.0418] | 0.0398 [0.0349, 0.0447] | 16 / 0 |
| BP.run | 1,203 of 1,203 | 0.0784 | 0.0376 | 0.0408 [0.0356, 0.0461] | 0.0408 [0.0356, 0.0461] | 0 / 0 |

The lowest family gain was 0.0182 [0.0144, 0.0220], on chains, under both solvers. Thus rule G2 passed for VE.run and for BP.run. BP.run hit its 150-sweep limit on 9 problems with the benchmark mapping and on 0 problems with `STV.compile`. All 9 limit hits were in the dup family, and 8 of them were at small counts.

### By family

| Family | Problems, VE | VE, benchmark | VE, STV | VE gain [95% CI] | BP, benchmark | BP, STV | BP gain [95% CI] |
|---|---:|---:|---:|---|---:|---:|---|
| bench4 | 239 | 0.0990 | 0.0538 | 0.0451 [0.0322, 0.0585] | 0.1081 | 0.0607 | 0.0474 [0.0333, 0.0632] |
| chain | 240 | 0.0550 | 0.0369 | 0.0182 [0.0144, 0.0220] | 0.0550 | 0.0369 | 0.0182 [0.0144, 0.0220] |
| dag | 240 | 0.0482 | 0.0212 | 0.0271 [0.0173, 0.0385] | 0.0500 | 0.0244 | 0.0256 [0.0158, 0.0373] |
| loopy | 239 | 0.0407 | 0.0155 | 0.0252 [0.0145, 0.0376] | 0.0425 | 0.0160 | 0.0265 [0.0160, 0.0382] |
| dup | 229 | 0.1144 | 0.0431 | 0.0713 [0.0618, 0.0817] | 0.1356 | 0.0497 | 0.0859 [0.0742, 0.0980] |

The dup family had the largest gain. There, the benchmark mapping makes one factor for each part of the split evidence. Thus the same arc enters the model two or three times. BP.run used all 240 or 243 problems of each family.

### By count regime

| Regime | Trials per source or arc | Problems, VE | VE, benchmark | VE, STV | VE gain [95% CI] | BP, benchmark | BP, STV | BP gain [95% CI] |
|---|---|---:|---:|---:|---|---:|---:|---|
| Small | 1 to 5 | 387 | 0.1095 | 0.0544 | 0.0551 [0.0453, 0.0663] | 0.1159 | 0.0563 | 0.0596 [0.0495, 0.0703] |
| Mixed | 1, 2, 5, 10, 20, 50 or 200 | 399 | 0.0757 | 0.0370 | 0.0387 [0.0305, 0.0478] | 0.0810 | 0.0391 | 0.0419 [0.0327, 0.0515] |
| Large | 50 to 200 | 401 | 0.0294 | 0.0114 | 0.0180 [0.0134, 0.0229] | 0.0383 | 0.0173 | 0.0211 [0.0157, 0.0270] |

The gain decreased when the counts increased, but it stayed above 0. The [summary](results/stv/summary.csv) also gives each family at each regime. There are 15 cells and two solvers. Three of these 30 results had an interval that included 0, all at large counts. They were bench4 under VE.run, 0.0002 [−0.0002, 0.0006], bench4 under BP.run, −0.0001 [−0.0003, 0.0002], and dag under VE.run, 0.0001 [−0.0000, 0.0003]. Rule G2 applies to families, not to cells.

### Ablation

Mode Plugin keeps the merge but uses rows t = s. Thus the step from the benchmark mapping to Plugin shows the merge only. The step from Plugin to Jeffreys shows the Jeffreys rows only.

| Part | Solver | Gain, overall [95% CI] | Gain, dup | Gain, small counts | Gain, large counts |
|---|---|---|---|---|---|
| Merge only | VE.run | 0.0103 [0.0081, 0.0125] | 0.0532 [0.0436, 0.0633] | 0.0032 [0.0013, 0.0053] | 0.0178 [0.0133, 0.0227] |
| Merge only | BP.run | 0.0123 [0.0095, 0.0151] | 0.0607 [0.0487, 0.0729] | 0.0041 [0.0002, 0.0075] | 0.0209 [0.0155, 0.0270] |
| Jeffreys rows only | VE.run | 0.0283 [0.0239, 0.0330] | 0.0258 [0.0195, 0.0328] | 0.0557 [0.0459, 0.0663] | 0.0002 [0.0001, 0.0003] |
| Jeffreys rows only | BP.run | 0.0286 [0.0241, 0.0338] | 0.0252 [0.0189, 0.0321] | 0.0554 [0.0456, 0.0663] | 0.0001 [0.0000, 0.0002] |

In the four families without repeated sentences, Plugin gave the same MAE as the benchmark mapping (gain 0.0000). This identity is also a check of the pipelines. The Jeffreys rows gave the gain at small and mixed counts. The merge gave the gain on repeated sentences, and this gain increased with the count. In the dup family at large counts, the VE.run MAE decreased from 0.1046 to 0.0163. Repeated factors count the same evidence two or three times, so this error does not decrease when n increases.

### Calibration

`STV.beliefs` returns `(stv p c)` for each variable, and `STV.interval` reads c on the logit scale. The table pools all (problem, variable) pairs of a group. A calibrated 95% interval gives a coverage near 0.95 and a mean z² near 1.

| Group | Pairs (problems) | Coverage [95% CI] | Mean z² [95% CI] |
|---|---:|---|---|
| All, bench4 to dup | 9,018 (1,203) | 0.941 [0.934, 0.948] | 1.179 [1.070, 1.310] |
| bench4 | 840 (240) | 0.946 [0.924, 0.965] | 1.011 [0.846, 1.184] |
| chain | 1,920 (240) | 0.945 [0.932, 0.958] | 1.024 [0.912, 1.138] |
| dag | 2,400 (240) | 0.945 [0.931, 0.958] | 1.272 [0.991, 1.624] |
| loopy | 2,400 (240) | 0.931 [0.916, 0.946] | 1.340 [1.093, 1.703] |
| dup | 1,458 (243) | 0.940 [0.921, 0.958] | 1.064 [0.914, 1.231] |
| Small counts | 3,006 (401) | 0.934 [0.921, 0.947] | 1.352 [1.074, 1.699] |
| Mixed counts | 3,006 (401) | 0.945 [0.932, 0.957] | 1.129 [0.987, 1.298] |
| Large counts | 3,006 (401) | 0.943 [0.931, 0.955] | 1.056 [0.966, 1.159] |

Rule G3 passed. No pair was missing, and no z was infinite. The interval is calibrated on average, but not in each cell. Chain at small counts had a coverage of 0.914 [0.884, 0.942]. Dag at small counts had a mean z² of 1.622 [0.956, 2.530], and loopy at small counts had 1.659 [1.029, 2.683]. Small counts on graphs with two-parent nodes gave the heaviest tails.

### Problems with no source sentence

In the nosource group, the root A has no source sentence. `STV.compile` gives such a root the zero-evidence source `(stv 0.5 0)`. This group is not part of rules G2 and G3.

| Measure | VE.run | BP.run |
|---|---|---|
| MAE, benchmark mapping | 0.0777 | 0.0777 |
| MAE, STV.compile | 0.0673 | 0.0686 |
| Gain, 120 problems | 0.0105 [0.0067, 0.0147] | 0.0092 [0.0050, 0.0135] |
| Gain, large counts | 0.0000 [−0.0001, 0.0002] | 0.0001 [−0.0000, 0.0002] |

| Calibration | Pairs | Coverage [95% CI] | Mean z² [95% CI] |
|---|---:|---|---|
| All variables | 840 | 0.965 [0.944, 0.982] | 0.944 [0.740, 1.201] |
| Root A only | 120 | 0.950 [0.908, 0.983] | 0.899 [0.707, 1.108] |

In chain6, each of the 60 roots got p = 0.5, c = 0.5 and the interval 0.0589 to 0.9411.

### Native PLN.Query as a reference

PLN.Query with 12 steps returns a proof, not a marginal of the product model. Thus this table is a reference and not a rule. The MAE columns use only the (problem, variable) pairs that have a p from PLN.Query and from both VE pipelines. The last column scores each missing p as 0.5.

| Group | Pairs with all three answers | MAE, PLN.Query | MAE, benchmark mapping VE | MAE, STV VE | Problem MAE with missing p = 0.5: PLN / benchmark / STV |
|---|---:|---:|---:|---:|---|
| All, bench4 to dup | 5,039 of 9,018 | 0.1968 | 0.0798 | 0.0371 | 0.2935 / 0.0748 / 0.0350 |
| bench4 | 658 of 840 | 0.1885 | 0.1028 | 0.0553 | 0.2400 / 0.1005 / 0.0537 |
| chain | 858 of 1,920 | 0.0810 | 0.0810 | 0.0557 | 0.2612 / 0.0550 / 0.0369 |
| dag | 1,510 of 2,400 | 0.2331 | 0.0580 | 0.0261 | 0.3159 / 0.0482 / 0.0212 |
| loopy | 1,355 of 2,400 | 0.2498 | 0.0586 | 0.0213 | 0.3466 / 0.0423 / 0.0157 |
| dup | 658 of 1,458 | 0.1637 | 0.1485 | 0.0526 | 0.3037 / 0.1273 / 0.0474 |
| Small counts | 1,218 of 3,006 | 0.3061 | 0.1662 | 0.0766 | 0.3871 / 0.1179 / 0.0565 |
| Mixed counts | 1,648 of 3,006 | 0.2117 | 0.0864 | 0.0418 | 0.3042 / 0.0771 / 0.0371 |
| Large counts | 2,173 of 3,006 | 0.1243 | 0.0263 | 0.0115 | 0.1892 / 0.0294 / 0.0114 |

PLN.Query answered 56% of the pairs (5,095 of 9,018). On chains, it had the same MAE as the benchmark mapping on the same pairs. On a chain, native modus ponens gives the same update as the factor model with t = s.

## How the comparison works

The [benchmark code](tests/evaluation/stv.py) generates each problem in Python with `Random(100000 + pid)`. The design, the counts and the decision rules were written before the first run of this benchmark. That first run was outside this repository. This run from the repository gave the same accuracy and calibration numbers in all shown digits.

| Family | Shapes | Problems per shape and regime | Problems |
|---|---|---:|---:|
| bench4 | chain, diamond, ring and two_loops of [tests/benchmark.py](tests/benchmark.py) | 20 | 240 |
| chain | 6 and 10 nodes | 40 | 240 |
| dag | 8 and 12 nodes, each node after A gets 1 or 2 earlier parents | 40 | 240 |
| loopy | 8 and 12 nodes, a DAG and then back arcs that close directed cycles, about 1.5 arcs per node and at least one back arc | 40 | 240 |
| dup | chain6, diamond and dag8, the trials of each arc split into 2 or 3 sentences when the arc has 2 or more trials | 27 | 243 |
| nosource (report only) | dag8 and chain6 with no source sentence on the root A | 20 | 120 |

- **Truth.** Each source and each arc gets a true theta from U(0.05, 0.95). The truth is the exact P(X = 1) of the true product model, by enumeration. A source gives the factor (1 − theta, theta). An arc gives the rows (0.98, 0.02) and (1 − theta, theta).
- **Evidence.** Each source and each arc gets n Bernoulli(theta) trials. A sentence with k successes in n trials has s = k/n and c = n/(n + 1). Each sentence has its own stamp. All sources and arcs of a problem use one count regime. Small counts draw n from 1 to 5, mixed counts from {1, 2, 5, 10, 20, 50, 200}, and large counts from 50 to 200.
- **Pipelines.** All pipelines run in PeTTa through the probe of `run.py`, on the current checkout. The table shows the MeTTa expression for each problem.

| Pipeline | Expression |
|---|---|
| Benchmark mapping, VE | Python makes one factor per sentence with t = s and does not use c. Then `(VE.run fs x () ())` for each variable. |
| Benchmark mapping, BP | The same factors, then `(BP.run fs 150 0.000000001 0.8)`. |
| STV, VE and BP | `(STV.compile kb Jeffreys)`, then the same VE.run or BP.run call. |
| Ablation, merge only | `(STV.compile kb Plugin)`: the merge with rows t = s. |
| Confidence | `(STV.beliefs kb vars Jeffreys)`, then `(STV.interval b 1.96)` for each belief. |
| Reference | `(PLN.Query kb x 12)` for each variable. |

The recorded run used the `VE.run` and `BP.run` of the main branch, because this change does not touch them. Thus the benchmark-mapping numbers are the same as on the main branch. A later change of `BP.run` can change the last bits of the BP numbers.

- **Metrics.** The MAE of a problem is the mean of |p − truth| over all its variables. The gain is MAE(benchmark mapping) − MAE(STV), paired by problem. Each 95% CI is a percentile bootstrap over problems with 2,000 resamples and `Random(0)`.
- **Calibration.** The coverage is the share of (problem, variable) pairs with lo ≤ truth ≤ hi. The z value is (logit p − logit truth)/sd with sd = sqrt((1 − c)/(p(1 − p))). The bootstrap moves all pairs of a problem together.
- **Missing answers.** A comparison uses a problem only when both pipelines give p for all its variables. A BP result with status Limit is an answer. It counts and it is reported as a limit hit. A sensitivity column scores a missing p as 0.5 on all problems.
- **Rule G2.** For VE.run and for BP.run separately, the overall gain CI on bench4 to dup is above 0. Also, no family has a gain CI below 0.
- **Rule G3.** On bench4 to dup, the coverage is in [0.85, 0.99] and the mean z² is in [0.5, 2.0]. The rule uses the pooled point estimates.
- **Checks.** A Python copy of each VE pipeline, with pooled counts for the merge, agreed with PeTTa to 5.4e-15. STV.beliefs gave exactly the same p as the STV VE pipeline. The [summary](results/stv/summary.csv) records these differences.

The table shows the missing answers of each pipeline on all 1,323 problems.

| Pipeline | Problems with a missing p | Missing variables | Cause |
|---|---:|---:|---|
| Benchmark mapping, VE.run | 16 | 102 | Unsupported: sentences with s = 0 or 1 gave zero total weight. 14 were dup problems. |
| Plugin, VE.run | 3 | 24 | Unsupported |
| STV.compile Jeffreys, VE.run and BP.run | 0 | 0 | |
| Benchmark mapping and Plugin, BP.run | 0 | 0 | BP.run does not find a zero total weight. |
| STV.beliefs and STV.interval | 0 | 0 | |
| PLN.Query, all 1,323 problems | 1,008 | 4,763 of 9,858 | No belief on the term after 12 steps |

## Where the ideas come from

Two ideas come from the factor graph EDA of MOSES-MORK (`FactorGraph_EDA/eda.py`).

- **Confidence blend.** `_conditional_strength` uses c·s + (1 − c)·0.5. With n = c/(1 − c), this value is (s·n + 0.5)/(n + 1). That is the posterior mean of Beta(0.5, 0.5) after s·n successes in n trials, which is the Jeffreys posterior mean. `STV.compile` uses it in mode Jeffreys.
- **Revision of repeated rules.** `revise_factor_graph` merges the STVs of a factor that occurs two times with PLN revision. `STV.compile` merges all sentences on one term before it makes the factors. Thus the same evidence does not enter the model as two factors.

A first comparison of the two projects used the 4 graphs of [tests/benchmark.py](tests/benchmark.py) with 30 seeds each, 120 cases in total. Against exact enumeration, the FG-PLN exact solver had MAE **0.0000**, loopy BP.run had **0.070** [0.057, 0.082] and the MORK Beta graph had **0.389** [0.373, 0.405]. Thus the MORK Beta graph did not give good marginals. This benchmark tests two of its evidence ideas instead. That study and its code are outside this repository.

## Reproduction and limits

Run these commands from the repository root. Give another output directory after `stv` to keep the recorded results.

```sh
python3 run.py stv
python3 run.py check
```

- The recorded run used the vendored PeTTa on SWI-Prolog 11.0.0 for x86_64-linux and Python 3.14.10. It took about 3,700 s of wall time on a shared machine.
- The command starts 466 PeTTa processes. Each process gets 20 problems, or 5 problems for the confidence pipeline. A process that fails or passes the 180 s limit of `run.py` runs again with one problem for each process. No process failed in the recorded run.
- `python3 run.py check` includes a [smoke check](tests/eval_stv.py) of three small problems. It compares each VE pipeline with its Python copy and STV.beliefs with the STV VE pipeline.
- PeTTa measured the time of each pipeline without process start. These are single measurements on a shared machine, so use them only as an indication.

| Pipeline | Total s | Median s | Max s |
|---|---:|---:|---:|
| Benchmark mapping, VE.run | 86.4 | 0.0086 | 1.198 |
| STV.compile Jeffreys, VE.run | 97.0 | 0.0156 | 2.366 |
| Benchmark mapping, BP.run | 43.5 | 0.0203 | 0.700 |
| STV.compile Jeffreys, BP.run | 50.0 | 0.0302 | 0.455 |
| STV.beliefs and STV.interval | 2,900.3 | 0.2091 | 104.637 |
| PLN.Query | 57.9 | 0.0218 | 0.636 |

- `STV.beliefs` is the largest cost. It needs 1 + 2K exact VE.run solves for each target. K counts the merged sentences and the added zero-evidence sources. A loopy12 problem with 18 arcs has K = 19, so it needs 12 × 39 = 468 solves. The median time was 11.2 s for loopy12 and 6.4 s for dag12.
- The truth comes from the same model family as the pipelines, with the same factor form and the same 0.02 fallback. Thus the benchmark measures the error from finite evidence and repeated sentences. It does not measure a model mismatch. On graphs with cycles or with nodes that have two or more parents, the truth is the normalized product of the factors, not a causal model.
- Rule G3 uses the pooled point estimates. The small-count cells in the calibration section are weaker than the pooled result.
- The code review of the STV layer found these limits. The benchmark does not include these cases.
  - A cycle with no source sentence gets no zero-evidence prior. Only a root, a node with no incoming arc, gets one.
  - A nested Implication used as an antecedent gets a zero-evidence sentence, and this sentence becomes a non-uniform arc. In a probe, this changed P(B) from 0.488 to 0.351.
  - Three or more certain sentences (c = 1) on one term give a mean that depends on their order. Three or more empty sentences (c = 0) do the same.
  - The merge loses precision when 1 − c is below about 1e-7. Then the merged c can be smaller than the larger input c.
  - In mode Jeffreys, the c of a lone source does not come back unchanged. A source with c = n/(n + 1) comes back with (n + 1)/(n + 2). Thus a zero-evidence root gets c = 0.5, not 0.
