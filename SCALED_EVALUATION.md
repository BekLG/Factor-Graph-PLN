# Scaled evaluation of factor graph PLN


[Read the illustrated report](docs/ScaledEvaluation.pdf) · [LaTeX source](docs/ScaledEvaluation.tex) · [Vector plots](docs/plots/)
**Choose the solver by workload.** For a fresh 48-node chain, the hybrid solver's exact tree pass took 18.05 ms to return all marginals. After a change to the source prior, residual BP with cached messages took 8.58 ms and stayed within 1e-8 mean absolute error. On a strongly coupled three-node ring, exact elimination or junction calibration was faster and much more accurate than either BP schedule.

These results cover **14,400 measured solves**, 30 independent seeds per design, 14 admitted graph designs and 480 combinations of design, workload, phase and method. There were also 1,260 paired solver interventions and 540 synthetic forecast evaluations. See the [full results](results/scale/summary.csv), [designs and seeds](results/scale/manifest.json) and [individual runs](results/scale/).

## Speed and error for fresh graphs

Each row covers 30 seeds with all nodes requested. Latencies are in milliseconds. MAE averages absolute errors for the probability of state 1 across answered targets within a run and then across seeds. The reference is the normalized product of the factors. PLN strength is scored against this reference as a comparison between two inference semantics. Proof confidence is tested separately.

| Design | Method | Median | p95 | MAE | Limit hits |
|---|---|---:|---:|---:|---:|
| Strong ring, 3 nodes | Hybrid, junction tree | 0.59 | 0.61 | <1e-12 | 0 |
| | PLN, forward | 1.14 | 1.17 | 0.0204 | 0 |
| | Importance sampling | 0.90 | 0.93 | 0.0470 | 0 |
| | Synchronous BP | 10.10 | 10.55 | 0.2906 | 18 |
| | Residual BP | 13.11 | 22.05 | 0.2906 | 0 |
| Dense graph, 4 nodes | Hybrid, loopy fallback | 6.76 | 7.17 | 0.0276 | 0 |
| | Synchronous BP | 2.81 | 3.02 | 0.0276 | 0 |
| | Importance sampling | 1.24 | 1.27 | 0.0089 | 0 |
| Chain, 48 nodes | Hybrid, tree | 18.05 | 22.12 | <1e-12 | 0 |
| | Synchronous BP | 45.00 | 53.18 | <1e-8 | 0 |
| | Residual BP | 25.86 | 28.42 | <1e-8 | 0 |
| | Importance sampling | 10.21 | 10.48 | 0.3972 | 0 |

The hybrid solver took 1,440 tree paths, 450 elimination paths, 450 junction paths and 180 approximate paths. Its largest per-run MAE on the exact paths was 2.36e-16. A 72-byte largest-table budget admits the three-state pair and binary three-variable cliques. The dense four-variable clique needs 128 bytes, so the hybrid solver fell back to loopy BP. That choice added planning overhead while reproducing synchronous BP's error.

The strong ring illustrates two risks. First, 100 synchronous runs hit the iteration limit across all phases and target sets, all on that design. We retained their last estimates. Second, residual BP converged in every run but had nearly the same large error. For fresh all-target queries on this ring the mean hybrid advantage over synchronous BP was 0.2906 MAE (paired 95% bootstrap interval 0.2630–0.3122).

Sampling used 256 independent uniform proposals. On the 48-node chain the median effective sample size was only 1.57 on fresh all-target runs. Its short runtime came with unreliable estimates. For a single target on the same chain the tree solver still computed all beliefs, taking 18.58 ms. On the three-node ring the hybrid solver switched from junction calibration for all targets (0.64 ms) to elimination for one (0.35 ms).

## Native proof availability

The [retrieval harness](tests/evaluation/workloads.py) uses one vanilla PLN agenda with three premise-selection policies. Forward passes the entire KB. Backward keeps ancestors of the requested goals. Hybrid also requires reachability from the source. Each target has the same native limits of 12 steps, 10 task slots and 100 belief slots. A 100 ms deadline applies to the whole request, including selection. This is a post-run acceptance rule, not process preemption. No request timed out.

All **11,340 returned proofs** matched their replay with the extension loaded, including strength, confidence and evidence stamp. Of 11,610 native target requests, 270 abstained. All abstentions were the unsupported X4 premise on the fork graph. We added this stress case after observing that the chain and ring single targets left no irrelevant branches to filter. On the fork, selecting 5, 3 or 2 links yielded median single-target times of 0.585, 0.321 and 0.262 ms respectively, with the same MAE of 0.0987. This comparison is exploratory.

We ran native retrieval on the eight binary implication designs of up to six nodes that needed no extra observations. Larger chains and general tables have no native rows. All-target PLN runs issue one native query per goal. Numerical methods can return several marginals per solve.

## What changed with one setting at a time

The [ablation table](results/scale/ablation.csv) reports means and paired 95% intervals for the change from off to on. We randomized the order of solver variants per seed. These are separate measurements from the main latency table.

| Intervention | Design and phase | Mean ms, off → on | Paired change in ms |
|---|---|---:|---:|
| Reuse messages | Chain 48, update | 24.12 → 7.94 | −16.18 [−16.52, −15.87] |
| Residual scheduling | Chain 48, cold | 42.65 → 24.29 | −18.35 [−19.37, −17.38] |
| Residual scheduling | Dense 4, cold | 2.67 → 10.63 | +7.96 [7.89, 8.04] |
| Damping, rate 1 → 0.8 | Strong ring, cold | 7.28 → 8.88 | +1.59 [1.42, 1.78] |

On chain updates, cache reuse cut mean message writes from 1,046 to 350 and potential entries visited from 4,283 to 1,404. In the main sweep, cached residual BP completed 118 updates per second on this workload versus 55 for the exact tree method. For dense four-node graphs, fewer message writes did not compensate for priority queue and recomputation costs. Damping also increased strong-ring limit hits from 11 to 18 of 30 without a material accuracy gain.

## Forecasts and uncertainty

We separately simulated a binary hidden state, ten noisy frames and a reliability drawn from Beta(2,2). Each seed supplies 12 training trials, then 32 held-out binary outcomes at a common final state. The reliability either persists across the split or is drawn afresh. Only observations available by the cutoff enter filtering. The table shows the full model when reliability persists. Lower scores are better.

| Delay in ticks | Brier | Mean negative log likelihood | Parameter variance | Remaining outcome variance |
|---:|---:|---:|---:|---:|
| 0 | 0.1413 | 0.4288 | 0.00593 | 0.14622 |
| 3 | 0.1968 | 0.5770 | 0.00367 | 0.19619 |
| 7 | 0.2052 | 0.6003 | 0.00317 | 0.19846 |

Turning off temporal dependence resets visibility to 0.5 before each observation. Turning off sharing discards the 12 historical trials. With immediate frames, temporal dependence changed Brier loss by −0.0089 [−0.0275, +0.0046] and sharing by −0.0097 [−0.0359, +0.0142]. Neither interval excludes zero. The uncertainty unit is the seed, since outcomes within a simulated episode share the same latent state.

For filtered visibility q, parameter variance is q² times the posterior variance of reliability. Subtracting that contribution from p(1−p) gives the remaining conditional outcome variance. The [episode records](results/scale/episodes.jsonl.gz) include squared deviations from the forecast using the simulated reliability. Predictions and parameter variance agreed with 270 native MeTTa checks within 1e-12.

The [graph uncertainty table](results/scale/uncertainty.csv) separately measures error in the state-1 indicator variance and log partition function. On the hard-observation graph we also computed log evidence as log Ze − log Z for 30 seeds before and after the change. [Variable elimination and importance sampling](results/scale/evidence.jsonl.gz) had mean absolute log-evidence errors of 5.6e-17 and 0.155 respectively. Methods that do not expose a normalizer have blank cells.

## Reproduction and limits

Run these commands in order from the repository root. Pass the same alternative output directory after each command to preserve the recorded results.

```sh
python3 run.py scale
python3 run.py score
python3 run.py ablate
```

- The default vendored PeTTa ran on SWI-Prolog 9.2.9 for x86_64-darwin. Native and hybrid calls are timed inside PeTTa. Indexed synchronous and residual log-space kernels and importance sampling are timed in Python. Differences therefore reflect implementation costs as well as algorithms.
- Cold means a fresh solver in a loaded runtime. Warm repeats the same request. Update raises the source prior by 0.15. Only residual BP reuses messages in the main sweep. Other solvers rebuild. Startup, reference calculations and final printing are excluded. The original benchmark remains a separate command.
- Both BP methods use tolerance 1e-9 and rate 0.8. Synchronous BP gets 150 sweeps, residual BP gets 150 times the number of incidences in individual updates. Residual scheduling gives every eighth turn to the oldest eligible message.
- Exact enumeration covers up to eight variables. Larger chains use exact forward marginal propagation. At 96 nodes the input would require 382 entries, above the configured 256-entry cap. The last measured chain had 48 nodes and 190 entries. This is an experimental cutoff, not a measured machine limit.
- Peak RSS is a process high-water mark, reaching 92,056 KiB for child processes and 28,712 KiB for Python. It includes earlier work and cannot rank individual solvers by memory. Reads count evaluated potential entries in instrumented Python methods. Updates count directed writes. Uninstrumented values are blank.
- The [summary](results/scale/summary.csv) uses nearest-rank p95 and reciprocal mean latency for serial throughput. Differences compare each method with synchronous BP on the same seeds, using 1,000 paired bootstrap resamples. Single and all-target measurements repeat seed assignments. They are not additional independent replicates. Inferences are descriptive for these designs.
