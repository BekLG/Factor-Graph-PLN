# Experimental protocol for proof-preserving Factor Graph PLN

**Nahom Senay · iCog Labs and singularityNet**

**Version 1.0 · Proposed study · 20 December 2026**

The main question is whether a solver that chooses an inference method from the graph and the request can answer more queries accurately within a fixed budget. Two additional tests ask whether loading the extension changes native proofs and whether carrying state forward improves predictions from real sensors.

This document specifies a prospective experiment. The [existing synthetic results](../SCALED_EVALUATION.md) informed the design. They are development evidence and will stay separate from the new evaluation. The external data importers, reference adapters and resource-controlled runner are planned work. Freeze this protocol, the instance manifest and the analysis code before scoring the held-out data.

## 1. Decisions the experiment will support

| Question | Primary comparison | Independent unit and decision |
|---|---|---|
| Can the planner answer more requests accurately? | Frozen hybrid policy versus synchronous BP on UAI MAR | Paired difference in the fraction of reference-backed instances answered within budget at mean total variation (TV) ≤ 0.01. Claim improvement only if the 95% interval lies above zero. |
| Does reuse reduce update cost? | Cached versus freshly initialized residual BP on identical BIF updates | Per-network median paired speedup. Require a lower 95% bound above 1 and no decrease in accurate completion on that network. |
| Are native proofs preserved? | Vanilla PeTTa versus the same runtime with the extension loaded | Every matched proof must preserve strength, confidence and primitive evidence stamp. One confirmed mismatch blocks the preservation claim. |
| Does temporal dependence improve forecasts? | Filtered versus independent-frame predictions on UCI Occupancy | Paired change in daily mean Brier loss at a five-minute horizon. Lower favors filtering. Treat this single-site result as exploratory. |

Only the first row is confirmatory. The 0.01 tolerance is a study choice. Repeat the analysis at 0.001 and 0.05 as sensitivity checks. A missing trustworthy reference leaves accuracy unknown. Publish the number of such cases and the completion rate over **all** eligible instances.

## 2. Benchmark registry

### A. Discrete graphical models

Download the named discrete BIF files from the [bnlearn Bayesian Network Repository](https://www.bnlearn.com/bnrepository/). Each file supplies a model. The evidence patterns we generate from it are simulated observations.

| Network | Variables | Directed edges | Role |
|---|---:|---:|---|
| ASIA | 8 | 8 | Development. Enumerate the full joint and verify every marginal. |
| ALARM | 37 | 46 | Development. Tune resource estimates and test multistate evidence. |
| INSURANCE | 27 | 52 | Evaluation. Measure effects of multiple parents. |
| HAILFINDER | 56 | 66 | Evaluation. Compare cardinalities and table sizes. |
| ANDES | 223 | 338 | Evaluation. Measure compilation and query cost separately. |
| PIGS | 441 | 592 | Evaluation. Test repeated local structures. |
| LINK | 724 | 1,125 | Evaluation. Measure memory pressure. |
| MUNIN (full) | 1,041 | 1,397 | Evaluation. Test the largest named network. |

Use the [UAI inference competition archives](https://uaicompetition.github.io/uci-2022/results/benchmarks/) for independent instances. Download **MAR** (variable marginals) and **PR** (partition function) from both headings. Use the 2014 tuning sets for development and the 2022 final evaluation sets for scoring. This is a local comparison on public instances, with its own limits and scoring rules.

- Include every parseable instance and its official evidence. Keep MAR and PR separate. Follow the [UAI model specification](https://uaicompetition.github.io/uci-2022/file-formats/model-format/) for scopes and table indexing. Preserve unnormalized potentials and zeros.
- Hash the canonical model and evidence separately. Deduplicate exact repeats within a task. Quarantine any final model found in development, including variants with different evidence. Preserve all exclusions and their reasons. Group related instances by the distributed family identifier where available.
- Keep the native ordering of states and map every result back to it. Record source log base and convert PR values to natural log once. Do not assume an archive includes verified exact solutions.

### B. Logic and proof provenance

Use the [ProbLog Friends and Smokers cyclic example](https://dtai.cs.kuleuven.be/problog/tutorial/tutslides/02_more.html) unchanged as the public fixture. Archive its program hash, ground facts and queries. Treat the generated cases below as **derived workloads**, reported separately.

1. Generate directed friendship rings of 4, 8, 16, 32 and 64 people. For each ordered non-self pair outside the ring, add a link with probability 1/N. Use the fixture's probabilistic rule parameters. Save sampled edges and stable primitive fact IDs.
2. Add controlled MeTTa fixtures for a chain, a diamond with shared evidence, a cycle, an unsupported goal and a retracted observation. Test a duplicated ID and two distinct IDs with equal truth values.
3. Use ProbLog as a probability reference only for translations that preserve the same independent choices and logical consequences. On tiny programs enumerate possible worlds and compare query probabilities before admitting a translation. Preserve sharing when a single fact appears in multiple proofs.
4. Test native STVs only on explicitly authored PLN premises. Publish a mapping of rule, confidence, evidence ID, context and time for each supported premise. Keep unsupported translations visible. Never manufacture confidence from a BIF probability.

### C. Observed temporal data

Use Luis Candanedo's [UCI Occupancy Detection dataset](https://archive.ics.uci.edu/dataset/357/occupancy+detection) ([DOI](https://doi.org/10.24432/C5X01N), CC BY 4.0). It contains 20,560 records with temperature, humidity, light, CO₂, humidity ratio and a binary occupancy label derived from timestamped photographs. Preserve attribution and document transformations.

- **Official split replication.** Fit on `datatraining.txt` and report `datatest.txt` and `datatest2.txt` separately. This replication evaluates contemporaneous classification. File names alone do not establish a forward forecast.
- **Prospective split.** Pool and sort by timestamp. Collapse identical duplicates and quarantine conflicting timestamps. Split whole calendar days in chronological order at the floor of 60% and 80% of distinct days. Reserve the last block for one final evaluation. Publish the actual dates, missing intervals and class counts. Abort this track if a partition is empty.
- At origin time t predict occupancy at t, t+5 and t+15 minutes using only sensor values through t. Require an exact target timestamp in the same split. Break sequences at gaps longer than one minute and omit pairs spanning a gap. Reset filters at sequence boundaries. Never supply evaluation labels as inputs.
- Fit preprocessing, thresholds and observation likelihoods on training data. Use a two-state occupancy model with Laplace-smoothed transition counts and per-state sensor histograms using training quartiles, merging tied cuts. Use a uniform pseudocount of one per bin. Marginalize missing sensors. Start from training prevalence. Advance the transition matrix without future observations for the requested horizon.
- Compare training prevalence, regularized logistic regression per horizon, an independent-frame model and the temporal model. For the independent comparison use the same emissions and horizon propagation but reset the prior before each frame. Fit feature scaling on training only. Select logistic regularization from C = 0.1, 1, 10 by validation Brier loss, breaking ties toward smaller C. Fit separate models for each split protocol.

## 3. Methods and reference answers

| Method | Eligible tasks | Control |
|---|---|---|
| Native PLN on PeTTa | Matched logical premises | Same rule library, agenda, ordering, evidence and budget with extension off and on |
| MeTTa tree, elimination and junction-tree solvers | Finite tables within budget | Force each applicable solver individually as well as testing automatic selection |
| Indexed synchronous and residual BP | MAR and supported updates | Same precision, damping, initialization and message budget |
| Importance sampling | MAR and PR where implemented | Record proposal, effective sample size and number of draws |
| Frozen hybrid policy | MAR and BIF requests | Charge planning, compilation and fallback time to the request |
| External exact reference using pgmpy variable elimination or libDAI junction tree | Supported model and task | Separate process, version and conversion path. Use a solver exposing the normalizer for PR. |
| ProbLog | Equivalent probabilistic programs | Check grounding and possible-world semantics before scoring |

**Reference hierarchy.** Enumerate when the joint has at most 1,000,000 assignments. Otherwise use a documented exact competition answer or an independently computed exact solution. Allow reference generation 30 minutes and 16 GiB per instance on a separate host if necessary. Cross-check overlapping exact solutions to absolute tolerance 1e-8 in probabilities and 1e-6 in log Z. Quarantine disagreements for investigation. Label approximate competition answers and inter-solver agreement separately. Never score a method against itself.

For BIF, construct one factor per complete child CPT, retaining all parents. Check nonnegative finite entries, dimensions, label order and conditional row sums within 1e-6. Log exceptions without silently renormalizing the input. Confirm that an unobserved normalized network has Z = 1. Test observed and impossible evidence, deterministic zeros, disconnected components and a permuted three-state table. Zero mass produces an explicit impossible-evidence status. Undefined posteriors are excluded from probability error and scored separately for correct detection.

**Planner under test.** Use a tree pass on forests. Otherwise use a deterministic min-fill order with variable ID as the tie breaker. Estimate dense table bytes using eight bytes per entry and the product of cardinalities. If the largest estimated table is at most 128 MiB, attempt elimination for one target or junction calibration for multiple targets. Otherwise use synchronous BP. Keep a separate process memory limit for all live tables. Freeze this proposed policy before evaluation. Report the earlier 72-byte policy only as a historical control.

## 4. Reproducible workload construction

Use master seed 1977. Derive a random stream for each purpose from the first eight bytes of SHA-256 of the UTF-8 string `1977|track|model_id|replicate|purpose`, interpreted as unsigned big-endian. Use NumPy PCG64, pin its version and save the actual generated manifests. Keep model generation, evidence, solver randomness, execution order and resampling independent. Use replicate IDs 0–29 for generated cases.

| Workload | Construction | What the clock includes |
|---|---|---|
| Single | Use the last variable in the frozen random permutation | Preparation and answer for that target |
| All | Request every unobserved variable in source order | Entire request, including repeated native searches |
| Warm | Repeat the identical request within the same process | Lookup, validation and materialization |
| Update | Add one observation, then retract it in a separate step | Invalidation, recalculation and returned answers |
| Official UAI | Use distributed task and evidence without generated edits | Parsing, preparation and all required outputs |

For each BIF replicate, sample a complete assignment ancestrally in stable topological order. Randomly permute its variables. Reveal the first floor(0%, 10% or 30% of N) as nested evidence sets. Collapse duplicate counts on tiny graphs. Reserve the last variable as the single target and reveal the next unused non-target variable for the update. Compare cached and fresh methods on exactly the same remaining targets at each step. Check retraction against a fresh solve of the original problem. For all-target requests also record cost per returned target.

Use 30 solver seeds for stochastic methods on each fixed UAI input. Run the primary policy and BP deterministically. Average over solver seeds within an instance. For deterministic methods rerun timing five times with fresh processes, using the median. Preserve the complete fresh, warm, add and retract sequence within each repetition. Run methods in balanced randomized order. Timing repeats, repeated targets and alternative evidence levels do not create independent model samples.

## 5. Execution and resource controls

Run the main comparison on a dedicated Linux host with at least 32 GiB RAM. Pin a single physical CPU core, disable nested BLAS and OpenMP threading, run one job at a time and disable swap for the job. Record CPU, RAM, OS, kernel, compiler, library versions, precision, thread settings, PeTTa and PLN revisions, Git commit and dirty state. Keep other platforms in separate tables.

- Use a 120-second wall limit and 4 GiB process-tree memory limit per measured request, including planning. Enforce these with an external watchdog and cgroup, retaining the last status and peak memory. Record process startup separately. Use a loaded runtime with empty model caches for fresh solves. Also record end-to-end latency from process launch. Limit startup to 60 seconds.
- Start BP from uniform messages with update rate 0.8 and a global maximum absolute normalized-message change threshold of 1e-9. Allow 150 complete sweeps or 150 times the directed message count in individual writes. Verify the final global residual. For sampling use 4,096 uniform proposals, with 256 and 65,536 as sensitivity runs.
- Keep the historical native limits of 12 steps, 10 task slots and 100 belief slots per goal for the main logical comparison. Repeat with 120, 100 and 1,000 respectively to expose search truncation. Keep the wall limit per whole request. Record proof traces outside timing in both arms.
- Record model read, preparation, planning, inference, serialization, wall time and peak resident memory. Include selection costs in native timing. Report cached answers separately from recomputation. Disable any result cache in the message-reuse ablation.
- Before the full run, measure development throughput. Publish the manifest row count and projected CPU-hours by task, including reference generation. If the budget is infeasible, revise and timestamp the protocol before seeing test outcomes. Never drop a difficult family after timing it.

## 6. Scoring and analysis

### Graph inference

For variable i with reference distribution p and prediction q, compute **TV(i) = ½ Σₛ |pᵢ(s) − qᵢ(s)|** over every state. Average equally over requested variables within a request. Check finite entries in [0,1] and normalization to 1e-8. Also report maximum variable TV, state-1 MAE for historical binary comparisons and absolute natural-log partition error for PR. For evidence use log P(e) = log Z(e) − log Z. Score impossible evidence separately.

For the primary MAR outcome assign 1 only to a complete, valid answer returned before the deadline with mean TV ≤ 0.01 and an accepted solver status. Assign 0 to numerical failures, iteration limits, partial answers, timeouts and memory exhaustion. For five repetitions use the majority outcome and report instability. Keep the last iterate of a limited solve for a separately labeled diagnostic error. For stochastic methods average the binary outcome over all 30 seeds. If a required adapter is missing, mark the experiment incomplete and withhold the corresponding comparison.

Report median and p95 wall time, serial requests per second, peak memory, convergence, accurate completion, abstentions and timeouts with explicit denominators. Report latency on paired successes alongside unconditional completion. For update speedup use fresh time divided by cached time. Compute a median over repetitions, then over evidence levels within each replicate. Never substitute the timeout limit for a successful latency.

### Native proof checks

Match the goal, ordered rule applications, premise identities, context and tick. Compare unrounded native strength and confidence and the canonical evidence ID set. Log the original stamp order as well. Distinguish changed proof selection, unavailable proof, changed arithmetic and stamp mismatch. Report the fraction of goals answered in each arm and agreement over paired proofs. A graph posterior must never be inserted as a new independent STV in this test.

### Temporal predictions

Report Brier loss, negative log likelihood with probabilities clipped to [1e-12, 1 − 1e-12] for the logarithm only, and reliability plots with ten fixed equal-width bins and counts. Report per-day scores and the number of positive and negative labels. Compare methods at common origins. Publish missing prediction rates and score coverage before interpreting differences. Keep simulated shared-parameter variance checks separate from observed occupancy, where the true reliability is unknown.

### Uncertainty and reporting

Use 10,000 paired bootstrap resamples with percentile 95% intervals. For MAR weight unique models equally after averaging evidence variants within model. Resample model families together when related instances share a generator. Use model ID as the cluster only when family information is absent and disclose that limitation. For BIF resample complete evidence replicates within each network. For temporal data resample whole test days together across methods. With fewer than ten independent clusters show individual effects and ranges, omit interval-based claims and state the limitation. Report effect sizes and intervals for exploratory comparisons without selecting winners from the test set.

## 7. Ablations and diagnostics

Change one setting per pair. Keep inputs, hardware, budgets and all other parameters fixed. Report both accuracy and cost, including regressions.

| Contrast | Cases | Failure mechanism to inspect |
|---|---|---|
| Automatic planning versus forced exact or BP | BIF and MAR where eligible | Planning overhead, predicted table bytes versus observed memory |
| Synchronous versus residual updates | BIF and MAR | Queue cost, stale messages, limit hits, final residual versus TV |
| Rate 1 versus 0.8 | Loopy models | Oscillation and stable but inaccurate beliefs |
| Reinitialize versus reuse messages | BIF add and retract | Stale support and incomplete invalidation |
| Full KB versus ancestor filtering versus source-reachable ancestors | Logical fixtures | Lost premises, changed proofs and search time |
| Independent frames versus filtered state | Occupancy at all horizons | Dependence on recent observations |
| All sensors versus omitting one sensor at a time | Occupancy | Correlated evidence and calibration |
| Shared versus independent rule parameters | Existing simulated temporal control | Repeated use of the same uncertain parameter |

Plot accuracy against latency with failures counted alongside each panel, residual against TV, memory against largest table size, update speedup by network, and forecast loss by horizon. Show the fraction with verified references in each panel. Keep data from development, held-out runs and subsequent exploratory changes visibly separate.

## 8. Run sequence and publication checklist

**Step 1. Establish the current regression baseline.** These existing commands run from the repository root. Choose a new empty output directory for each synthetic rerun.

```sh
python3 run.py check
python3 run.py test
python3 run.py benchmark
python3 run.py scale results/protocol-control
python3 run.py score results/protocol-control
python3 run.py ablate results/protocol-control
```

The [current evaluation harness](../tests/evaluation/) implements synthetic controls. Its input cap, post-run timing threshold and process-wide memory readings cannot establish the new resource guarantees.

**Step 2. Build and validate the new benchmark adapters.** Start with ASIA, then ALARM, the UAI tuning archives, the cyclic program and the training split of Occupancy. Before implementation, add regression cases for each parser and adapter. Test table permutations, impossible evidence, one-step updates, exact retraction, evidence overlap, time leakage, timeout enforcement and deliberate out-of-memory termination. Use actual PeTTa in MeTTa integration tests. Resolve all reference disagreements on development fixtures before freezing.

**Step 3. Freeze and run.** Save immutable input hashes, exclusions, random streams, eligible method matrix, solver parameters, machine configuration and a tagged analysis revision. Generate the full job list before execution. On infrastructure failure rerun the identical job and preserve the failed attempt. Never retry algorithmic failures until they succeed. Resume by unique job ID.

**Step 4. Release an auditable record.** Use a new directory per study revision. Store at least the following artifacts.

| Artifact | Required contents |
|---|---|
| `manifest.json` | Dataset URL, access date, attribution, usage terms, SHA-256, model and family IDs, task, split, seed and software revisions |
| `jobs.jsonl` | Unique ID, method, eligible workload, inputs, target order, evidence changes, budgets, run order and repetition |
| `references.jsonl.gz` | Source, precision, exactness, values, checks and reasons for missing references |
| `runs.jsonl.gz` | Job ID, attempt, raw answer, status, failure detail, component times, memory, iterations, effective sample size, proof trace ID |
| `analysis/` | Per-instance scores, paired contrasts, reference coverage, uncertainty intervals, figures, exclusion log and reproduction instructions |

Reconcile every scheduled job with a terminal status. Regenerate the tables from raw records in a clean environment and verify a second run on the development fixtures. Publish retrieval instructions and checksums where redistribution rights are unclear. Retain the original attribution and license with redistributed data.
