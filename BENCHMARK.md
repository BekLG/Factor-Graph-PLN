# Loopy belief propagation and vanilla PLN on PeTTa

Vanilla Probabilistic Logic Networks (PLN) answered the target query faster in all 12 cases. Across the nine cases with loops, its mean absolute error against exact enumeration was **0.0705**, compared with **0.0995** for belief propagation (BP). The result depended on graph structure. BP was closer on all three diamonds and one of the three graphs with two loops. PLN was closer on all three rings and the other two graphs with two loops.

Loading the MeTTa extension preserved the native simple truth value (STV) and evidence stamp in **12 of 12 queries**. BP returns a separate probability distribution for each variable. The native proof retains its own strength, confidence and evidence.

## Results

Each row summarizes three sets of parameters. Times are medians in milliseconds. The time ratio divides the BP median by the PLN median. Mean absolute error (MAE) measures the distance between the target's enumerated probability and either PLN proof strength or BP probability. Lower values indicate closer agreement with the chosen probability model.

| Graph        | PLN ms |  BP ms | BP / PLN time | PLN MAE | BP MAE | BP sweeps |
| ------------ | -----: | -----: | ------------: | ------: | -----: | --------: |
| Chain        | 0.2551 | 1.0920 |         4.28× |  0.0000 | 0.0000 |     16–18 |
| Diamond      | 0.5310 | 5.5358 |        10.43× |  0.1274 | 0.0534 |     31–53 |
| Ring         | 0.4029 | 4.7460 |        11.78× |  0.0135 | 0.1426 |     36–93 |
| Two loops    | 0.6580 | 5.9710 |         9.07× |  0.0708 | 0.1024 |     27–34 |
| All 12 cases | 0.4860 | 5.0785 |        10.45× |  0.0529 | 0.0746 |     16–93 |

The timing comparison reflects two different requests. PLN searched for one target proof. BP computed every variable's marginal, then the benchmark scored one target. These timings support using native PLN for single proof queries on the tested graphs. They leave open how the methods compare when an application needs every marginal.

## What changed across graphs

**The chain provides a baseline.** Both methods matched enumeration to the displayed precision. Each node after A has a single parent, so applying native modus ponens repeatedly gives the same probability update as summing over that parent in the factor model.

**The diamond was BP's strongest case.** Two paths from A meet at D. Although the directed edges are acyclic, the factor graph contains a loop. PLN overestimated D's probability in all three cases and BP underestimated it. BP reduced mean absolute error by 58% relative to PLN. At seed 23, the exact marginal was 0.03875, BP returned 0.02005 and PLN returned strength 0.16168.

**The ring shows why convergence needs a separate accuracy check.** At seed 11, BP ran 93 sweeps and reached a residual below 10⁻⁹. It returned 0.13175 for C, while enumeration gave 0.36025 and PLN returned 0.35981. The messages had stabilized even though BP's estimate was off by 22.85 percentage points. This was the largest BP error in the run.

**The two-loop results varied by seed.** BP was closer at seed 23, but at seed 11 it estimated 0.00960 against an exact value of 0.19963. That miss contributed more than half of BP's total absolute error for this graph. With only three seeds, individual cases have a large effect on the ranking.

## How the comparison works

The [benchmark harness](tests/benchmark.py) used binary variables and seeds 11, 23 and 47 for each graph. It drew A's prior from 0.30 through 0.70 and implication strengths from 0.35 through 0.85 in increments of 0.01. The source confidence was 0.5 and each implication confidence was 0.75.

| Graph     | Directed implications                                 | Target |
| --------- | ----------------------------------------------------- | ------ |
| Chain     | A → B → C                                             | C      |
| Diamond   | A → B → D and A → C → D                               | D      |
| Ring      | A → B → C → A                                         | C      |
| Two loops | A → B → C → A and B → D → A, with A → B included once | D      |

For an implication X → Y of strength _s_, the benchmark used the following factor, based on the 0.02 fallback in native modus ponens.

|         | Y false | Y true |
| ------- | ------: | -----: |
| X false |    0.98 |   0.02 |
| X true  | 1 − _s_ |    _s_ |

Python enumerated all 8 or 16 assignments, multiplied A's prior weight by every edge factor, and divided the total weight with the target true by the total weight of all assignments. With cycles or multiple parents, this product defines a particular joint distribution. The resulting error scores measure agreement with that distribution. They cannot establish real-world predictive accuracy or assess PLN confidence calibration.

The benchmark ran on the default vendored PeTTa runtime with SWI-Prolog 9.2.9 for x86_64-darwin. Native PLN used a 12-step budget with task and belief queue limits of 10 and 100. BP used synchronous sweeps, a weight of 0.8 on new messages and a 150-sweep limit. All runs converged when the largest pre-damping L1 message change fell below 10⁻⁹.

Each method received one warmup and five timed evaluations per case. PeTTa measured elapsed time inside the process, including native agenda tracing and excluding startup, program loading and final result printing. The table summarizes the per-case medians. The harness also replayed each native query with the extension loaded and checked the complete printed answer for exact equality.

## Reproduction and next experiment

The [recorded results](benchmark-results.txt) contain each seed's estimates, timings, sweep count and residual. The [implementation](src/bp.metta) and harness are available at repository revision `b493f00`. From the repository root, follow the [runtime setup](README.md#run-locally) and run

```sh
python3 run.py test
python3 run.py benchmark
```

The next benchmark should time one target and all targets separately on the same graphs. It should also vary graph size and coupling strength across more seeds, retaining exact enumeration wherever feasible. The ring at seed 11 is a useful regression case because a convergence check alone would miss its large marginal error.

## Follow-up validation of ring seed 11

The independent Python solver and PeTTa agree on both message directions, normalizers, residuals and all beliefs across 437 sweeps of the frozen cases (absolute and relative tolerance 1e-12). The trace uses one-based factor IDs counted from the end and zero-based states in vector order. Run `python3 run.py check` for the comparison or `python3 -B tests/audit.py` for the Python calculations.

Holding A's prior and A → B → C fixed gives the following estimates for C.

| C → A strength  | Enumeration |         BP | Sweeps |
| --------------- | ----------: | ---------: | -----: |
| Edge removed    |  0.35980800 | 0.35980800 |     18 |
| 0.02            |  0.05168393 | 0.05168393 |     19 |
| 0.20            |  0.16816752 | 0.06422539 |     43 |
| 0.40            |  0.26806240 | 0.08559905 |     63 |
| 0.64 (original) |  0.36025489 | 0.13175346 |     93 |
| 0.80            |  0.40981354 | 0.18788457 |    120 |

At 0.02 the rows are identical. The edge still reweights A but no longer couples it to C. The gap vanishes both here and when the edge is removed. On the original ring both solvers converge to the same inaccurate BP fixed point for the specified product model. Native strength 0.359808 comes from evidence IDs 1, 2 and 3. The proof excludes edge 4, so its proximity to the ring marginal does not demonstrate exact cyclic inference.

## Diamond model sensitivity

The frozen benchmark normalizes the entire product once. For the alternative model, multiply the two incoming rows for D and normalize over D separately for each (B,C) pair. This explicit conditional table preserves the upstream distribution. The original product also reweights B and C by the sum of each row product. Both mappings use only strengths and the 0.02 fallback.

| Seed | Exact edge product | Exact conditional table | BP on conditional table |
| ---- | -----------------: | ----------------------: | ----------------------: |
| 11   |         0.20619729 |              0.26440534 |              0.17156445 |
| 23   |         0.03875236 |              0.06166043 |              0.03978584 |
| 47   |         0.08279036 |              0.11285459 |              0.07264233 |

The first two columns isolate the change of model. Comparing the last two isolates BP error within that alternative. The original benchmark keeps its original reference distribution.
