# Progressive ConceptNet evaluation on PeTTa

[Issue #3](https://github.com/Nahom32/Factor-Graph-PLN/issues/3) asks how vanilla PLN and Factor Graph PLN behave as a knowledge base grows. We indexed progressively larger subsets of the [PLN-RAG ConceptNet background file](https://github.com/singnet/PLN-RAG/blob/ea3eb5e4036fdd2d99381fc5e40624314923d3f9/data/conceptnet/conceptnet_background.metta) and passed the same local premises to each solver.

**Retrieval determined most missed answers.** With the full input, both methods lost 327 of 1,200 positive queries before inference. Native PLN returned 872 proofs and confidence-aware BP recovered 873 positives. Median native query time was about 3.9 times shorter. This experiment measures a large index with bounded local inference. Each solver sees at most eight links.

## Progressive results

Each row uses the same 1,200 queries. Reachable counts queries with any surviving two-hop path in that prefix. Retrieved counts those retaining a path after the shared retrieval limit. Median milliseconds cover retrieval and PeTTa inference on retrieved queries, including abstentions. The [summary CSV](results/conceptnet/summary.csv) includes p95 times and the [archive](results/conceptnet/) includes per-query records.

| Input rows | Indexed after masking | Reachable | Retrieved | PLN hits | BP hits | PLN ms | BP ms | Index MiB |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1,000 | 991 | 30 | 30 | 30 | 30 | 0.372 | 1.678 | 0.30 |
| 5,000 | 4,931 | 32 | 32 | 32 | 32 | 0.434 | 1.582 | 1.45 |
| 10,000 | 9,856 | 46 | 46 | 46 | 46 | 0.366 | 1.509 | 2.84 |
| 25,000 | 24,660 | 115 | 112 | 112 | 112 | 0.364 | 1.531 | 7.32 |
| 50,000 | 49,313 | 331 | 307 | 307 | 307 | 0.481 | 1.998 | 12.59 |
| 101,295 | 99,880 | 1,200 | 873 | 872 | 873 | 0.620 | 2.423 | 23.30 |

The full index took 48.2 ms to build from parsed records. Its size is the additional live Python allocation measured with tracemalloc on a separate build. It excludes the source records and solver state. The cumulative maximum child RSS reached 35,212 KiB. It cannot distinguish the two solvers. Full-input p95 was 0.878 ms for PLN and 3.980 ms for BP. These single-run figures are descriptive. Other checks ran concurrently during part of the sweep.

### Holdout and retrieval

The pinned file contains 101,295 statements over seven relations. Only the 78,263 IsA links participate in reasoning. Remove all 1,415 non-self IsA links that have a distinct two-hop alternative in the original graph. Recheck after simultaneous removal. Exactly 1,200 targets still have a path, including 36 with more than one intermediate concept. The other 215 links remain masked.

To ensure nonempty early stages we chose 15 single-path and 15 multi-path targets with seed 1977 and placed their supporting edges first. The remaining statements were shuffled once. Each stage is a prefix of this order. These early samples deliberately favor supported queries. A fixed target can disappear under the cap as additional neighbors enter the index.

For each source, rank outgoing IsA links by descending confidence with original line number breaking ties. Keep up to eight, then fill remaining slots from their outgoing links in the same rank order, excluding self and source returns. Selection cannot see the target. If the target is absent, count a miss without invoking either solver. The separate retrieval control on the full file gave the following upper bounds on recall.

| Link cap | 4 | 8 | 16 | 32 | 64 |
|---|---:|---:|---:|---:|---:|
| Targets admitted | 595 | 873 | 1,098 | 1,176 | 1,200 |

Only the eight-link setting was scored through both solvers. Of 36 full-index multi-path targets, retrieval retained at least one path for 19 and multiple paths for 10. Both solvers recovered all ten. Every returned native stamp included only IDs from the selected premises and the source assumption. Native PLN abstained on the single-path query from cloud to physical_phenomenon.

### Meaning of a hit

We ask whether Y follows when X holds. Assign X the test premise STV (1,1) with stamp 0. Map IsA to a directed implication using the original STV and source line number as its unique evidence ID. This operational test does not establish equivalence to a native inheritance calculus. Concepts receive local safe identifiers. No held-out target sentence enters the graph.

* Vanilla PeTTa uses PLN.Query with 12 steps, 10 task slots and 100 belief slots. A hit requires a returned proof. All returned strengths were 1.
* Factor Graph PLN runs STV.compile in Jeffreys mode followed by BP.run with 150 sweeps, tolerance 1e-9 and update rate 0.8. A hit requires convergence and target probability at least 0.5. All input strengths are 1. Confidence c sets the true-antecedent row to (1+c)/2, with fallback 0.02. This is an assumed mapping, without calibration against ConceptNet trial counts.
* Both methods use the same 100 ms post-run acceptance threshold. The internal clock includes STV compilation for BP. It excludes serialization, PeTTa startup, loading and printing. Native queries run first within each batch. The two arms have different internal algorithms and stopping rules.

Full-input recall was 72.67% for PLN and 72.75% for BP. These are **positive-only** holdouts. A path lookup alone would recover the same 873 targets as BP. This design cannot establish precision, calibration or superiority in general knowledge completion.

We also enumerated the normalized binary product conditional on X for every admitted query. At full size the largest absolute BP difference was below 7e-11. The largest across all stages was 0.002465 for man to person at 50,000 statements, where BP converged to 0.997386 versus 0.994921 by enumeration. This checks numerical inference under the mapping, independently of the truth of a ConceptNet statement.

### Incremental evidence

For each of the 30 fixed queries per stage, delete the second link of one support path, reinsert it and retrieve again. At full size the median insertion plus retrieval took 0.00465 ms. Sixteen retrieved lists changed. Every restored index and anchor retrieval matched a fresh rebuild.

A separate [Python residual BP control](tests/evaluation/conceptnet_updates.py) starts with a neutral all-ones table for a selected final link and then installs its measured table. The topology stays fixed. We alternate cached and fresh execution order, excluding the initial cache fill. Across 162 admitted anchor updates the largest difference was below 6e-10. For the 16 full-size cases median writes fell from 198 to 13 and median times from 3.606 to 0.164 ms. These are local numerical updates. They cannot establish a speedup for native PeTTa or arbitrary topology changes.

## Reproduce

Run from the repository root using the [launcher prerequisites](README.md). The archived run used Python 3.9.6, SWI-Prolog 9.2.9 on x86_64 Darwin and the vendored PeTTa. The [manifest](results/conceptnet/manifest.json) contains the expected SHA-256 and anchor queries. Use a new output directory to preserve the original results.

```sh
curl -fL https://raw.githubusercontent.com/singnet/PLN-RAG/ea3eb5e4036fdd2d99381fc5e40624314923d3f9/data/conceptnet/conceptnet_background.metta -o /tmp/conceptnet.metta
python3 -Bu run.py conceptnet results/conceptnet-repeat --dataset /tmp/conceptnet.metta
```

The [runner](tests/evaluation/conceptnet.py) verifies the input digest, writes each completed stage and flushes its summary before proceeding. The final controls archive contains retrieval counts and per-update timings. The source file stays outside the repository.

## Section 11.1 · Full-index retrieval budgets

Run `python3 -Bu run.py budgets results/budgets-repeat --dataset /tmp/conceptnet.metta` on the same verified input. Each cap gets an independent pass over the same 1,200 positives. We kept the eight-link experiment's mapping, solver settings and shared 100 ms post-run threshold. The [summary](results/budgets/summary.csv) separates retrieval misses, empty proofs, threshold rejections, deadline misses, convergence limits and execution errors. A failed paired batch is bisected to isolate failed requests.

| Cap | Max links used | Retrieval misses | Native abstentions | PLN hits | BP hits | Median PLN / BP ms |
|---:|---:|---:|---:|---:|---:|---:|
| 16 | 16 | 102 | 7 | 1,091 | 1,098 | 0.74 / 2.92 |
| 32 | 32 | 24 | 16 | 1,160 | 1,176 | 0.79 / 3.32 |
| 64 | 64 | 0 | 30 | 1,170 | 1,200 | 0.77 / 3.37 |
| 128 | 95 | 0 | 31 | 1,169 | 1,200 | 0.79 / 3.38 |
| 256 | 95 | 0 | 31 | 1,169 | 1,200 | 0.79 / 3.42 |
| 512 | 95 | 0 | 31 | 1,169 | 1,200 | 0.78 / 3.41 |
| 1,024 | 95 | 0 | 31 | 1,169 | 1,200 | 0.78 / 3.24 |

Neither method exceeded the deadline or produced an execution error. All retrieved BP estimates converged above the threshold. The largest two-hop neighborhood contains 95 usable links. Raising the cap above 128 repeats the same graphs. Native search retains the fixed 12-step agenda even as the premise list grows. These are descriptive positive recall results and the original eight-link control remains unchanged.

### Sense-specific ranking challenge

Run `python3 -B run.py ranking results/budgets-repeat --dataset /tmp/conceptnet.metta`. The [48 query records](results/budgets/ranking.json) contain the intended sense and label for each hand-selected candidate. Each of 12 sources has a positive verified against the simultaneous holdout, an incompatible class, a reachable hard negative and an unjudged candidate. The negatives are explicit sense-specific category judgments, not missing links assumed false. For example, a salmon in the fish sense is not a color. None of the hard negatives has a direct edge, yet all have a misleading two-hop path. These labels have no independent annotator review. The solvers see only the original ambiguous concept IDs.

| Method | Precision | Recall | F1 | Coverage | MRR | Hits@1 | Hits@3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Native | .500 | .917 | .647 | .611 | .708 | .500 | .917 |
| BP | .500 | 1.000 | .667 | .667 | .854 | .708 | 1.000 |

At cap 128, native strength and BP probability use a 0.5 threshold. Coverage counts answers among the 36 judged cases. Unknowns are omitted and missed positives reduce recall. Rank only answered, judged candidates by score rounded to eight decimals. Average first-positive rank metrics over uniform tie permutations, scoring zero when no positive was returned. Hits@3 measures positive coverage here because there are only three judged candidates per source.

BP accepted all 12 hard negatives and native accepted 11. Both missed all 12 easy negatives at retrieval, which is abstention rather than successful negative reasoning. This targeted ambiguity probe is too small and deliberately adversarial to estimate population accuracy.

### Depth, multiple paths and conflicting evidence

Run `python3 -B run.py paths results/budgets-repeat --dataset /tmp/conceptnet.metta`. This controlled experiment gives both mappings the same known support, bypassing retrieval. For each depth we enumerate up to two distinct simple paths per simultaneously hidden positive, in source file order. We randomly select up to 30 eligible pairs with seed 1977 plus depth. The two-path condition adds the second path to the first, including shared edges only once. The 144 depth-specific queries can repeat across depths.

| Depth | Queries | Pairs sharing edges | Mean clean Jeffreys score, one path | Two paths |
|---:|---:|---:|---:|---:|
| 2 | 30 | 0 | .914 | .991 |
| 3 | 24 | 14 | .873 | .976 |
| 4 | 30 | 18 | .840 | .959 |
| 5 | 30 | 18 | .803 | .950 |
| 8 | 30 | 28 | .713 | .884 |

Both arms use STV.compile and the same BP settings and deadline as the budget sweep. Plugin uses the revised strength directly. Jeffreys blends it with 0.5 using confidence. Plugin gave a mean clean score of 1 at every depth. Repeating the final premise of the first path with its original stamp changed neither solver's score in any of the 288 cases. Adding an opposite report with a distinct stamp and equal confidence lowered average scores to .688 and .583 respectively. Of the Plugin scores, 180 were within 1e-8 of 0.5. The [summary](results/budgets/paths.csv) retains both the original threshold and a post hoc tie band for this sensitivity.

| Probability of flipping each unique strength to zero | Plugin hits / 288 | Jeffreys hits / 288 |
|---:|---:|---:|
| 5% | 252 | 224 |
| 10% | 201 | 152 |
| 20% | 135 | 86 |
| 30% | 84 | 47 |

The same random uniforms determine flips across mappings and corruption rates. Hits require convergence and score ≥ 0.5. Over 2,016 cases each, Plugin reached the iteration limit 22 times and Jeffreys twice. There were no deadline misses. Plugin retained more positives under corruption, but this positive-only stress test cannot detect overprediction. Depth groups also differ in composition. The [raw records](results/budgets/paths.json.gz) retain links, stamps, scores and timing for all 4,032 runs.

### Cached versus fresh solves after evidence and graph changes

Run `python3 -B run.py changes results/budgets-repeat --dataset /tmp/conceptnet.metta`. At each cap of 8, 16, 32 and 64, sample 30 retrieved positives with at least one outgoing target link to a new node. Seed 1977 selects the samples. They can overlap across caps. Each sequence starts with a neutral target likelihood. Add a synthetic observation with likelihoods (0.1, 0.9), reverse the likelihoods, then retract it. Finally attach one real outgoing IsA link and its new leaf, then remove both. The cap limits initial retrieval, not the edit.

Both arms run Python residual BP at tolerance 1e-9 and rate 0.8 with 150 updates per incidence. Start fresh from uniform messages or reuse the previous converged state. For topology changes, rebuild adjacency and copy messages only for unchanged factors with matching evidence IDs and axes. Alternate arm order. Timings include construction or cache adaptation and inference, excluding retrieval and initial cache setup.

| Edit | Fresh median ms | Cached median ms | Fresh / cached median writes |
|---|---:|---:|---:|
| Add observation | 4.826 | 2.038 | 193.5 / 76.5 |
| Revise observation | 4.685 | 2.276 | 212 / 100 |
| Retract observation | 2.536 | 2.130 | 128.5 / 82 |
| Attach leaf | 3.247 | 0.405 | 166 / 13 |
| Remove leaf | 2.540 | 0.258 | 128.5 / 0 |

All 600 pairs converged and the maximum absolute difference across any node was 3.73e-9 or less. A leaf with normalized conditional rows and no observation leaves its parent's marginal unchanged. This explains the low write counts and limits generalization to topology edits that introduce cycles. Agreement checks consistency with a cold solve, not accuracy against ground truth. See the [per-cap breakdown](results/budgets/changes.csv) and [paired records](results/budgets/changes.json.gz).
