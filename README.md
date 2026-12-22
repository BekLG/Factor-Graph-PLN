# Temporal PLN in MeTTa

This package implements the temporal proof rules, Beta factor messages and binary time-chain examples from *Factor Graphs for Probabilistic Logic Networks*, revision 02. The inference code lives in [src/temporal.metta](src/temporal.metta) and [src/bp.metta](src/bp.metta). PeTTa evaluates the MeTTa. Python launches isolated processes, builds tests and supplies independent arithmetic checks. The [scaling guide](SCALING.md) covers optional indexed inference, streaming and parallel workers.

## Run locally

Use a POSIX shell, Python 3.9+ and SWI-Prolog with PCRE, SHA and Janus support. Tested on Linux with SWI-Prolog 10.0.1. The SWI executable must be on PATH. The two PeTTa source distributions and vanilla PLN are included, so there is no network checkout at run time. The core solver needs no third-party Python packages. The Hyperon adapter and its integration test use the optional `hyperon` package.

From the extracted TemporalPLN directory run

```sh
swipl --version
python3 run.py demo
python3 run.py test
```

For your own single-file MeTTa program, run `python3 run.py run my_program.metta`. The launcher loads the pinned PLN file, the extension and the supplied file into one program in a temporary directory. Omit duplicate imports. The program should be self-contained. You can also load the files directly using a PeTTa checkout.

```sh
cat vendor/PLN/lib_pln.metta src/temporal.metta src/bp.metta examples/fetch.metta > fetch-all.metta
sh vendor/PeTTa/run.sh fetch-all.metta -s
```

## Example

```metta
(= (G) (FG.trace (FG.new (Predict Lab Turn Visible 2) 0.5 0.5 0.02)
   ((Row 1 0 1 2 Hit) (Row 2 1 0 3 Hit) (Row 3 2 1 4 Miss)
    (Row 4 3 1 5 Hit) (Row 5 4 1 6 Pending))))
!(println! (FG.direct (G) 1))
!(println! (FG.answer (G) 1 (Sentence ((At Lab 7 Turn) (stv 0.6 0.5)) (10))))
```

The trace contains three eligible trials. The resulting rule has strength 2/3 and confidence 3/4. Applying it at tick 7 gives a visibility proof at tick 9 with STV (0.408, 0.15) and stamp (1 3 4 10). The graph separately estimates the rule parameter with a Beta(2.5,1.5) posterior. See [examples/fetch.metta](examples/fetch.metta) for a noisy observation, a native PLN.Query and filtering.

## Records and operations

- `(Predict ctx X Y d)` represents X at integer tick t predicting Y at t+d. Use a distinct ctx for every population, grounded entity binding, time unit and model version. Use nonnegative integer delays. `FG.ground` and `FG.lift` convert between a timed native implication and a predictive link. `FG.shift`, `FG.lead` and `FG.lag` change indices.
- A native `(Sentence (term (stv s c)) (ids ...))` carries a proof. Use globally unique primitive evidence IDs. `FG.mp`, `FG.td`, `FG.neg` and `FG.revise` call the vendor truth functions. Binary steps require disjoint stamps. `FG.td` takes two matching predictive sentences followed by the three aligned marginal STVs in antecedent, middle and consequent order. It adds delays. `FG.path` instead applies MP repeatedly. The two operations have different semantics.
- `FG.query facts anchors target steps` grounds each `(Anchor tick predictiveSentence)` and calls the native agenda. For native syllogistic deductions supply STV lookup definitions on the relevant timed atoms just as vanilla requires. `FG.answer graph k fact` returns a direct-rule MP proof and separate parameter moments. Its input must have disjoint evidence from the direct rule.
- `FG.new rule a b base` declares one shared Beta(a,b) with positive shapes and the background probability of Y when X is false. Use 0.5, 0.5 for Jeffreys' prior. The graph's background is configurable. The native MP fallback remains 0.02 regardless of that setting.
- `FG.ingest graph (Row id t p u obs)` checks u=t+d. p is the incoming probability of X. obs is Hit, Miss, Pending or `(Sensor L0 L1)` with nonnegative likelihoods for Y=0,1. `FG.put` additionally checks explicit context and predicates. `FG.trace` consumes a list in arrival order. All graph operations return immutable values. Reusing an ID replaces that trial. Use `FG.remove graph id` for retraction. The caller must assign the same ID to corrections and avoid aliasing the same observation under different IDs.
- `FG.direct graph k` uses only verified outcomes with p=1. For h hits in n eligible trials it stores s=h/n and calls native Truth_w2c(n/k). Pass k=1 for unit weights. A pending outcome or a false trigger supplies no count. An uncertain trigger can still inform the graph. Do not submit the same data as both prior counts and trial factors.
- `FG.posterior graph` returns `(Mix a b (weights ...) Z)`. For m+1 weights, entry j represents Beta(a+j,b+m-j) for j=0,...,m. Z is the product of conditional evidence normalizers for the supplied likelihood scale. `FG.mean` and `FG.variance` take this mixture. `FG.cavity graph id` excludes the named trial. `FG.out graph id p` predicts Y before that trial's reading. `FG.event graph id` and `FG.trigger graph id` condition Y and X on the reading. Never turn their results into fresh STVs.
- `FG.filter q steps` updates a binary state from prior q through ordered `(Step persistence onset L0 L1)` records. `FG.smooth q future` uses backward messages to revise the initial state, conditional on the future steps. Supply valid probabilities and likelihoods. To replay a late measurement rebuild the affected suffix from a stored filtered state.
- Nonmatching bindings, incompatible times, overlapping binary evidence, missing direct support, native empty results and impossible sensor evidence can give no solution. Use `(collapse ...)` to observe this as (). A native deduction guard can instead yield (stv 1 0), which is preserved.

## Message calculation and limits

For likelihood (L0,L1), define D(x)=(1-x)L0+xL1. A trial sends the affine likelihood (1-p)D(base)+pD(theta) to its shared rule. FG.in represents this by its endpoint values. FG.split multiplies each Beta component by the likelihood, splits it into success and failure branches and merges adjacent counts. FG.update normalizes the merged weights and shifts the common shape on hard evidence. A cavity mean computes the message back to the outcome. A fresh applicable event has probability E[theta]. This remains separate from the proof strength even when the prior changes it.

The temporal module implements exact sum-product for an independent-trial star per grounded rule and a separate fixed-transition binary chain, subject to floating-point precision. It does not implement joint inference over a hidden trajectory and shared parameters, automatic causal discovery or a persistent distributed AtomSpace. Do not apply the independent-trial update to correlated frames. A mixture of m noisy trials needs at most m+1 components and quadratic arithmetic in m. Lists and cavity recomputation favor small graphs. Long traces may underflow the reported evidence Z or backward messages. No speedup is claimed.

## Finite factor graphs

Run `python3 run.py run examples/loop.metta` for a [three-node cycle](examples/loop.metta) with a native proof and separate beliefs. Use `(BP.run factors maxSweeps tolerance rate)` for arbitrary finite discrete topologies, including disconnected components and parallel factors.

Each `(Factor ((A 2) (B 3)) ((1 2 0) (0 3 1)))` is a dense nonnegative potential. The outer index selects A, the inner index selects B. Use one axis per variable in scope order, distinct symbolic names within a scope and consistent positive integer cardinalities throughout. Every occurrence of a factor contributes to the product. Represent observations with unary factors such as `(Factor ((A 2)) (0 1))` for A=1. Rebuild the list and rerun after changing evidence.

Messages start uniform. Each synchronous sweep multiplies incoming messages except the recipient's, sums out other axes and normalizes. The rate in (0,1] weights the new message, with 1 giving undamped updates. The returned `(Result status sweeps residual ((Belief A (p0 p1)) ...))` reports the largest L1 change before damping. Use a positive integer sweep budget and nonnegative tolerance. `Limit` returns the last iterate. `Converged` indicates a small residual, with no guarantee of exactness on cycles. A zero normalization gives no solution. Damping can retain mass on impossible states and local consistency cannot establish global feasibility. Dense tables grow exponentially with arity, message lookups scan lists and products can underflow.

## Choosing a solver

The launcher loads all solver modules. Save these expressions in a file and use `python3 run.py run file.metta`.

```metta
(= (Model) ((Factor ((A 2)) (0.4 0.6))
            (Factor ((A 2) (B 2)) ((0.98 0.02) (0.2 0.8)))))
!(println! (VE.run (Model) B ((A 1)) (A)))
!(println! (Tree.run (Model)))
!(println! (Hybrid.run (Model) (A B) 64 150))
```

The conditional probability of B being true given A is 0.8. Without the observation the probability is 0.488. Solver outputs remain separate from native STVs.

| Entry point | Behavior |
|---|---|
| [VE.run](src/elimination.metta) `fs target evidence order` | Eliminate in the supplied order, appending omitted non-target variables. Use pairs of variable name and zero-based state for evidence. Returns natural logs of the original and restricted partition functions and a normalized target vector. |
| [Tree.run](src/tree.metta) `fs` | Collect then distribute messages once per forest. Returns log Z and all beliefs, or `Cyclic` for a factor graph with loops. |
| [Plan.run](src/planning.metta) `fs mode bytes` | Choose `MinFill` or `Weighted` for cardinality-weighted fill. Returns induced width, peak table bytes and order. `OverBudget` reports the same estimates. |
| [JT.build](src/junction.metta) `fs evidence bytes` | Build a calibrated junction forest. Reuse its value with `(JT.ask $jt A)` for each target. Rebuild when evidence changes. |
| [Hybrid.run](src/hybrid.metta) `fs targets bytes sweeps` | Process queried components independently. Use tree BP on forests, elimination for one cyclic target or junction calibration for several. If the exact plan exceeds the budget, use damped BP with rate 0.8 and tolerance 1e-9. Reject oversized input tables. |

The budget estimates the largest dense table at eight bytes per cell. Interpreter overhead, concurrent tables and total memory are outside that estimate. Direct VE and tree calls have no allocation guard. The exact algorithms work in ordinary floating point and take logs after summation, so severe underflow can resemble zero support (`Unsupported`). Use valid finite inputs. Supply unary factors for observations when the solver has no evidence argument.

[STV.compile](src/stv.metta) `kb mode` turns PLN sentences into factors. First it merges the sentences on one term: PLN revision for disjoint stamps, else it keeps the sentence with the higher confidence (the earlier one on a tie). The revision weights c1(1-c2) and c2(1-c1) equal the PLN weights c/(1-c) and also accept c = 1: a certain sentence wins, and two certain or two empty sentences get equal weights. A root with no source sentence gets the zero-evidence source (stv 0.5 0). Its factor is uniform, so no marginal changes, but the root and its children carry its prior uncertainty. A source `(Sentence (X (stv s c)) ids)` gives `(Factor ((X 2)) (1-t t))` and an arc `(Sentence ((Implication X Y) (stv s c)) ids)` gives `(Factor ((X 2) (Y 2)) ((0.98 0.02) (1-t t)))`. Mode `Plugin` uses t = s, which is the benchmark mapping. Mode `Jeffreys` uses the Beta(0.5, 0.5) posterior mean t = (s*n + 0.5)/(n + 1) with n = c/(1-c), which equals c*s + (1-c)*0.5. `STV.beliefs kb targets mode` solves each target with VE.run and returns `(Belief X (stv p c))`. Its c = n_eff/(n_eff + 1) comes from a first-order delta method over the Beta variances of all t and needs 1 + 2K exact solves for K merged sentences. This c holds only parameter uncertainty and stays separate from native proof confidence. Read c on the logit scale: `STV.interval (Belief X (stv p c)) z` returns `(Interval X lo hi)`, the inverse logit of logit(p) ∓ z·sd with sd = 1/sqrt(p(1-p)(n_eff + 1)) and n_eff = c/(1-c). A symmetric interval on p is too narrow when an input has fewer than 10 observations. Edge cases: c = 1 gives (p, p), p = 0 or 1 with c < 1 gives (0, 1), and c = 0 uses the formula.

### Cycle regions and sampling

[Region.run](src/regions.metta) takes a list of groups of factors, a byte budget and a sweep limit. Put each factor occurrence in exactly one group. This two-level form of generalized BP multiplies each group's factors into a dense outer region and exchanges messages through singleton variables. It can absorb a small cycle exactly. It does not implement arbitrary overlapping region hierarchies.

[IS.run](src/importance.metta) takes factors, target, seed and draw count. It samples uniformly and returns `(Draw weight state)` records. Normalize by total weight and reject all-zero batches. [Gibbs.run](src/gibbs.metta) takes factors, target, blocks, initial assignment, seed and sweep count. For example, use `((A B) (C))` and `((A 0) (B 0) (C 0))` for a three-variable graph. Partition all variables into small blocks and start from a supported assignment. Each sweep returns a unit-weight draw. Use integer seeds from 1 through 2147483646.

The [sampling checks](tests/test_sampling.py) compare estimates of P(C=1) against enumeration. Each sampler uses four fixed seeds and 1,344 joint weight evaluations per seed. Gibbs evaluates six assignments per sweep, discards 32 sweeps and retains 192. This matches density evaluations only. Exact enumeration needs just eight assignments here. Grouping all three edges into a single region reproduced both exact answers within 1e-12.

| Ring | Exact | Importance estimate ± SE | Importance ESS | Gibbs estimate ± SE | Gibbs ESS | R-hat |
|---|---:|---:|---:|---:|---:|---:|
| 11 | 0.360255 | 0.353498 ± 0.01215 | 1299 | 0.347656 ± 0.06129 | 50 | 1.135 |
| 47 | 0.173276 | 0.168985 ± 0.00722 | 1001 | 0.186198 ± 0.04684 | 68 | 1.015 |

SE denotes estimated Monte Carlo standard error. Effective sample size (ESS) uses normalized weights for importance sampling and 16-sweep batch means for Gibbs. The unsplit R-hat of 1.135 on ring 11 indicates substantial between-chain disagreement. The short runs serve as regression tests and give limited precision.

## PeTTa benchmark

The [scaled evaluation](SCALED_EVALUATION.md) compares 14 graph designs across 30 seeds each, including fresh solves, repeated requests, changed evidence, held-out forecasts and solver ablations. See the [per-configuration summary](results/scale/summary.csv) for timings and paired intervals. The [STV evaluation](STV_EVALUATION.md) compares `STV.compile` with the benchmark mapping on 1,323 simulated problems and measures the calibration of `STV.interval`.

The [inbox evaluation](INBOX_EVALUATION.md) times `BP.run` before and after the sorted inbox change in one PeTTa process, on the 12 benchmark cases and 24 larger graphs.

The [ConceptNet evaluation](CONCEPTNET_EVALUATION.md) measures shared two-hop retrieval, native PLN and confidence-aware BP across six knowledge-base sizes from 1,000 to 101,295 statements.

The optional [ConceptNet controls](CONCEPTNET_CONTROLS.md) compare vanilla PLN, two FG mappings and PeTTaChainer under paired search budgets, predicate filtering and STV perturbations. The [five-configuration comparison](CONCEPTNET_FINDINGS.md#at-a-glance) separates returned proofs from accepted answers. The [numerical audit](CONCEPTNET_FINDINGS.md#exact-decisions-and-approximation-error) checks loopy BP against exact model probabilities and flags undefined posteriors.

The [standard benchmark protocol](docs/EXPERIMENTAL_SETUP.md) defines the proposed external evaluation on Bayesian networks, UAI competition tasks, probabilistic programs and real occupancy measurements.

Use the [dataset inventory](benchmarks/README.md) to fetch and verify the pinned external datasets, reproduce the split audit and inspect structural profiles without running inference.

Run `python3 run.py benchmark` to reproduce the [per-case measurements](benchmark-results.txt). The default PeTTa runtime ran three fixed seeds per topology on SWI-Prolog 9.2.9 for x86_64-darwin. Times are medians across seeds of five warm timings per seed after one warmup. PeTTa's clock excludes process startup, program loading and final printing. Native agenda tracing is included. PLN.Query uses 12 steps and default queues for one target. BP computes all marginals with rate 0.8, tolerance 1e-9 and at most 150 sweeps.

| Graph | PLN ms | BP ms | PLN mean absolute error | BP mean absolute error |
|---|---:|---:|---:|---:|
| Chain | 0.255 | 1.092 | 0.00000 | 0.00000 |
| Diamond | 0.531 | 5.536 | 0.12737 | 0.05342 |
| Ring | 0.403 | 4.746 | 0.01346 | 0.14262 |
| Two loops | 0.658 | 5.971 | 0.07078 | 0.10239 |

The [benchmark](tests/benchmark.py) enumerates every binary assignment and normalizes the product of the source prior and edge potentials. Each implication of strength s contributes rows (0.98, 0.02) and (1-s, s), following native MP's fallback. With multiple parents or cycles this defines a particular joint model. Error measures distance from its target marginal for both proof strength and BP probability. The model does not encode proof confidence. All 12 queries answered, all BP runs converged, and every native strength, confidence and stamp matched with the extension loaded. These small examples measure different workloads and cannot establish general speed or accuracy rankings.

## Verification

Both `check` and `test` replay the [frozen benchmark](tests/frozen.json) against vanilla PLN and the temporal extension. They verify each two-step MP proof, including its intermediate sentence, final STV and evidence IDs. They also distinguish empty revision results from overlapping evidence and compare all BP sweeps with an independent Python solver. See the [ring and diamond experiments](BENCHMARK.md#follow-up-validation-of-ring-seed-11).

For a small graph, replace `BP.run` with `BP.trace` to print an update per edge and a belief summary per sweep. An edge record contains the sweep, factor occurrence (counting from the end starting at 1), variable, cavity normalizer and vector, factor normalizer and undamped vector, L1 residual and damped vector. Vector positions are states starting at zero. A converged trace can still describe impossible evidence, as the odd cycle in [the enumeration checks](tests/audit.py) demonstrates.

`python3 run.py check` runs exact comparisons of the printed MeTTa results, including empty answers, in separate vanilla and extended processes. Seeded cases cover MP, revision, negation, deduction, boundary values, a two-link path and a native query with its stamp. Independent rational enumeration checks the mixed graph and temporal chain to 1e-12 tolerance. The known answers are in [tests/checks.py](tests/checks.py).

`python3 run.py upstream` runs all 16 upstream example/rule files in both configurations and compares their 21 assertion lines. The default run is strict. RavenInduction uses PeTTa's own lib_pln as written upstream. The differential suite always loads trueagi-io/PLN directly.

The October PeTTa snapshot reports an unknown father/3 in the unmodified Direct.metta example in both configurations. To reproduce the compatibility run use

```sh
python3 run.py test --petta vendor/PeTTa-October --compat-direct
```

Only after observing the same failure twice, the optional flag updates two type signatures in temporary copies of Direct.metta. It changes no truth functions, test bodies or expected values. See [test-results.txt](test-results.txt), [october-results.txt](october-results.txt) and [example-output.txt](example-output.txt).

## Provenance

- [trueagi-io/PLN](https://github.com/trueagi-io/PLN/tree/ab458c96c8c5500175545cca4960216bf4bbe43c), MIT. The original source, tests and license are under vendor/PLN.
- [PeTTa default](https://github.com/trueagi-io/PeTTa/tree/700707a68053640846dc5e36e38d54a6b5503869) and [PeTTa October](https://github.com/trueagi-io/PeTTa/tree/ee5cacb6a6ecdd554a1c773aaf47e9a0f8a5af0f), MIT. Each runtime subset includes src, lib, run.sh, README and LICENSE. SWI-Prolog itself is external.
- N. Geisweiller and H. Yusuf, [Probabilistic Logic Networks for Temporal and Procedural Reasoning](https://doi.org/10.1007/978-3-031-33469-6_9), 2023. The factor-graph implementation is an extension of their temporal formulation.
