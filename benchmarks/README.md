# External benchmark inventory

Run from the repository root with Python 3.9+ and curl.

```sh
python3 datasets.py fetch
python3 datasets.py verify
```

Both commands accept `--cache PATH` (default `.datasets/`, ignored by Git). Fetch downloads missing files over HTTPS, checks SHA-256 before atomic installation and verifies cache hits. Verify works offline and fails on missing files. A mismatch stops the command. Inspect the upstream change before updating [sources.json](sources.json). Use a fresh cache directory to retry an altered local copy. The snapshot date and hash identify unversioned sources. For the ProbLog tutorial we pin both the full HTML and the unescaped cyclic example without surrounding markup.

The catalog records attribution and source terms. The [UCI Occupancy archive](https://doi.org/10.24432/C5X01N) is CC BY 4.0. We found no explicit file-level grant on the linked [bnlearn](https://www.bnlearn.com/bnrepository/), [UAI](https://uaicompetition.github.io/uci-2022/results/benchmarks/) or [ProbLog](https://dtai.cs.kuleuven.be/problog/tutorial/tutslides/02_more.html) catalog pages. Check the upstream terms before redistribution. Raw downloads stay local.

## Assignments and leakage

Run `python3 datasets.py split` after verification. Use `--output PATH` to regenerate [splits.json](splits.json) separately. No solver is invoked. Exclude records whose status differs from `include`.

- ASIA, ALARM, the ProbLog example and both UAI tuning tasks are development data. The remaining six BIF networks and both 2022 final tasks are held out. No extra validation subset is taken from these public final sets.
- For UAI we hash the graph type, cardinalities and sorted factor fingerprints. Each fingerprint includes its ordered scope and exact decimal table entries. This handles differences in whitespace, factor order and decimal spelling, while preserving repeated factors. Evidence uses a separate hash of sorted variable-state pairs. BIF hashes use whitespace-normalized decompressed files. These checks do not detect renumbered isomorphic models or equivalences across formats. The family field is a filename heuristic.
- Matching models in different splits are quarantined in the later split regardless of task or evidence. Within a split, different evidence or tasks remain eligible. Group by model for analysis. Among 526 UAI model/evidence pairs there are 246 unique model hashes. Ten have multiple evidence assignments. The tuning PR instance grid10x10.f10 duplicates Grids_12. One exact repeat is excluded, leaving 120 development MAR, 120 development PR, 88 final MAR and 197 final PR instances. No tuning/final match was detected.
- Occupancy has two separate protocols. Keep the official training and two test files distinct. For chronological runs pool by timestamp, collapse identical records and quarantine conflicts. Split whole days at the floor of 60% and 80%. In February 2015, days 2–11 are development, 12–14 validation and 15–18 held out. The 20,560 rows contain no cross-file timestamp overlap. Keep the protocols independent and never train a chronological model on the official split.

## Graph profiles

`python3 datasets.py profile` verifies the cache and regenerates both manifests. [profiles.json](profiles.json) contains 534 entries keyed by split record ID, including the flagged duplicate for auditing. This covers eight BIF files and 526 UAI entries before conditioning. ProbLog programs and sensor readings have no fixed factorization at this stage.

- Cardinalities and arities are frequency tables. Each BIF child and its parents form one scope. UAI scopes retain their declared order.
- Edges, components and density use the undirected primal graph. Connect variables sharing a factor once, count isolated variables and divide edge count by n(n−1)/2 for n > 1. Density is zero for a singleton.
- Cycle counts give the dimension of the cycle space (edges minus vertices plus components), separately for the primal and bipartite factor graphs. They do not enumerate simple cycles.
- The treewidth upper bound uses minimum current degree with variable-index tie breaking. Fill neighbors into a clique at each elimination. After a budget of two million candidate neighbor pairs, bound the remaining width by the largest remaining component size minus one and retain the maximum with earlier degrees. The 11 capped entries have potentially loose bounds. No width here certifies optimality.

| Network | Variables | Primal edges | Factor cycle rank | Width upper bound |
|---|---:|---:|---:|---:|
| ASIA | 8 | 10 | 1 | 2 |
| ALARM | 37 | 65 | 10 | 4 |
| INSURANCE | 27 | 70 | 26 | 7 |
| HAILFINDER | 56 | 99 | 11 | 4 |
| ANDES | 223 | 626 | 119 | 17 |
| PIGS | 441 | 806 | 152 | 12 |
| LINK | 724 | 1,738 | 412 | 19 |
| MUNIN | 1,041 | 1,843 | 357 | 8 |

## Common factor graph importers

After fetching the sources, run `python3 datasets.py import --split development` to validate the development set. Omit the split to stream every included model through the importer. This step uses the standard library and does no inference.

```python
from fgscale.importers import uai

model = uai("MARKOV 2 2 3 1 2 1 0 6 1 2 3 4 5 6", "example", "1 0 1")
assert model.factors[0].scope == ("1", "0")
assert model.project("dense")[0][2] == [[1, 2], [3, 4], [5, 6]]
```

Each model retains its source ID, ordered state labels, factor identifiers, scopes, zero-based evidence and query names. The final axis varies fastest. Conditional tables put the child last and must sum to one per row within 10⁻⁶. The importer retains source weights, including zeros and unnormalized Markov potentials. A positive weight that underflows to zero fails validation.

- `bif(text, source)` reads discrete networks with unquoted labels and explicit parent rows or child-fastest tables. Labeled rows can arrive out of order.
- `uai(text, source, evidence="0")` reads dense MARKOV and BAYES inputs with a single evidence assignment.
- `logic(text, source)` supports finite positive, function-free probabilistic facts and rules such as Friends and Smokers. Use lowercase predicate names, constants or uppercase rule variables, conjunctions and ground queries with optional `_` wildcards. Each ground probabilistic clause has one shared switch. Recursion starts from false and unrolls to the least fixed point. Negation, annotated disjunctions and built-ins are outside this subset. Grounding enumerates substitutions and is intended for small programs.

Use `model.project()` for PeTTa records. It retains dense or sparse storage by default. Pass `"dense"` or `"sparse"` to force a layout for source tables. Missing sparse entries have zero weight. Projection adds unary evidence and unit factors for isolated variables. Use `model.symbols` to translate dataset identifiers to safe solver names. Import does not assign STV confidence or evidence stamps to external potentials.

### Independent checks

The optional comparison uses Python 3.11 and writes [import-check.json](import-check.json). Use `--output PATH` for a separate results directory.

```sh
python3.11 -m venv .venv/import-check
.venv/import-check/bin/python -m pip install -r benchmarks/requirements-import.txt
.venv/import-check/bin/python datasets.py compare
```

| Source | Reference | Included entries | Values checked | Maximum absolute difference |
|---|---|---:|---:|---:|
| BIF | pyAgrum | 8 | 135,614 | 0 |
| UAI MAR | pyGMs | 208 | 4,863,775 | 0 |
| UAI PR | pyGMs | 317 | 12,207,010 | 0 |
| Friends and Smokers | ProbLog | 1 | 28 queries | 1.11 × 10⁻¹⁶ |

For BIF we compare ordered state labels and reindex reference tensors by variable name. Structural zeros must agree exactly and the absolute tolerance is 10⁻⁶. For UAI we compare evidence assignments and require exact equality after aligning scope axes. We selected pyGMs because pyAgrum 3.5.1 returned a different assignment of weights for factor 10 (zero-based) of tuning MAR Pedigree_11. The file declares scope (9, 8, 10). For states (0, 0, 1) the file and pyGMs give zero, while the pyAgrum tensor indexed by name gives 0.5.

For the development logic fixture we enumerate upstream switch assignments independently for each compiled query and compare against ProbLog with absolute tolerance 10⁻¹². These checks measure import fidelity. They include no held-out inference or solver accuracy measurements.

## Bayesian network workloads

Use the pinned environment above to regenerate the [BIF draws](bif.jsonl) and [network summary and ASIA controls](bif.json) after fetching the sources.

```sh
.venv/import-check/bin/python datasets.py bif --output /tmp/bif-run
cmp benchmarks/bif.jsonl /tmp/bif-run/bif.jsonl
cmp benchmarks/bif.json /tmp/bif-run/bif.json
```

Use `--split development` or `--split held-out` to generate only that group. The command appends the split to both filenames. The manifest contains 30 replicates per network. Each line stores the source ID, model hash, split, replicate, seeds, complete sampled states in BIF declaration order, a permutation of zero-based variable indices and nested observation counts. Keep the complete assignment inside the workload generator. Only the selected evidence and requested targets go to a solver.

The [experimental protocol](../docs/EXPERIMENTAL_SETUP.md) defines the seed derivation. Here the track is `BIF`, the model ID is the filename including `.bif.gz`, and the purposes are `assignment` and `permutation`. NumPy 2.4.6 PCG64 supplies independent streams. Sampling follows a stable topological order with source order for simultaneously ready variables. Draws use the actual mass of the selected CPT row to accommodate rounding. Stored factor weights are unchanged.

For each replicate, reveal the first floor of 0%, 10% and 30% of the permutation. ASIA collapses the first two counts to zero. The 240 draws give 690 evidence settings and **1,380 sequences** across the two target modes. There are 300 development and 1,080 held-out sequences. Sequences from the same replicate share a sampled assignment.

- `evaluation.bif_requests.requests(model, record, count, mode)` takes a parsed model and one decoded line. Use `single` to reserve the last variable or `all` to request unobserved variables in declaration order.
- Run the returned fresh, warm, add and retract steps in one process. The addition reveals the next unused variable. Retraction restores the original targets and evidence. Run `step.fresh()` separately for an uncached comparison with identical inputs. The workload generator does no timing or held-out scoring.
- ASIA enumeration visits all 256 assignments. The joint mass is 1. All eight marginals agree with analytical values to 12 decimal places. Three separate controls cover a missing lung observation given smoking, conflicting smoking reports and lung cancer with the deterministic OR set to false. Missing values remain queryable. Conflicting reports fail before inference. The last case has zero mass. Both invalid cases have undefined posteriors and stay outside probability-error averages.

## UAI competition workloads

Run the following commands after fetching the archives and setting up the independent check environment. The default run writes [uai.json](uai.json), keyed by the same IDs as [splits.json](splits.json).

```sh
.venv/import-check/bin/python datasets.py uai
.venv/import-check/bin/python datasets.py uai --split development --output /tmp/uai-run
python3 datasets.py uai --split held-out --output /tmp/uai-run
```

The split commands write `uai-development.json` and `uai-held-out.json`. The latter only checks input handling. No official solutions are bundled in the four pinned archives.

### Request and result handling

Use `evaluation.uai_io.Request.load(row, archive)` with an inventory row and an open ZIP file. It pairs the model with its own `.evid` file. The [UAI model format](https://uaicompetition.github.io/uci-2022/file-formats/model-format/) determines scope order and state indices. The [UAI result format](https://uaicompetition.github.io/uci-2022/file-formats/result-format/) determines variable order, cardinalities and the PR log base. The reader selects the final solution after any `-BEGIN-` markers.

- For MAR, solve for `request.targets` and pass a mapping from original variable names to probability vectors to `request.write`. The writer restores evidence as point masses. The reader requires every variable in source order. Each entry must lie in [0,1] and each row must sum to one within 10⁻⁸. Score only unobserved targets.
- For PR, `request.write` accepts natural log Z with the official evidence applied. It writes log₁₀ Z. The reader converts that file value to natural log once. For unnormalized models this quantity may differ from log P(e). Report zero mass separately as impossible evidence without a finite PR value or posterior.

### Development checks and coverage

| Outcome | MAR | PR |
|---|---:|---:|
| 2014 tuning, numerically checked | 17 | 17 |
| 2014 tuning, over the development table budget | 103 | 103 |
| Duplicate excluded | 0 | 1 |
| 2022 final, reserved without inference | 88 | 197 |

The numerical check conditions on evidence, plans minimum-degree elimination with numeric ID tie breaking and stops if the sum of planned dense table sizes exceeds 4,000,000 entries. This local preparation limit bounds stored clique entries. It does not measure process memory or establish that other methods are infeasible. Budget cases remain in the inventory without a numerical reference from this check.

For feasible tuning models, log-space elimination computes log Z and reconstructs marginals from conditional tables. All 7,317 MAR distributions passed normalization, evidence and file round-trip checks. Of these, 7,257 were unobserved. A separate pyGMs parse and elimination checked log Z and the last remaining variable's distribution for each model. The maximum absolute differences were 4.55 × 10⁻¹³ for natural log Z and 3.79 × 10⁻¹⁴ for a state probability. MAR and PR share the same 17 checked model/evidence pairs. These numbers describe adapter validation only. Independent checks of every marginal and held-out solver comparisons remain separate work.

## Independent development references

Use the Python 3.11 environment above with a C++14 compiler and GMP (including its C++ headers and library). Set `GMP_PREFIX` if GMP is installed outside `/opt/homebrew`, for example `/usr` on Linux. The build uses the Boost headers in the isolated environment. It supplies a compatibility header for the older TR1 map name used by this libDAI revision.

```sh
.venv/import-check/bin/python -m pip install -r benchmarks/requirements-reference.txt
git clone https://github.com/dbtsai/libDAI.git .venv/libdai-source
git -C .venv/libdai-source checkout --detach 6df66a8ce7eb6f669bae933ab6ec35bbba56182f
sh tests/build_libdai.sh
.venv/import-check/bin/python datasets.py references
```

The command reads only development inputs. It uses unobserved ASIA and ALARM and every included 2014 tuning entry with its distributed evidence. Matching model and evidence hashes share a computation across MAR and PR. [Coverage and discrepancies](references.json) lists the input IDs, method versions, conversion paths, precision, failed attempts and pairwise errors. [Answer vectors](reference-answers.json.gz) are indexed by the first matching input ID. No 2022 final network is solved.

- The audit enumerator multiplies exact decimal fractions of projected weights for joints with at most 1,000,000 assignments. It converts marginal ratios and the log normalizer to float64.
- The local NumPy elimination check uses the UAI tuning budget and log-space tables. Source declaration order breaks ties, including on BIF names.
- A separate pgmpy worker constructs a discrete Markov network and queries individual marginals with VariableElimination. It supplies no partition value. The development pilot limits repeated queries to networks with at most 100 variables that pass the local dense plan.
- A separate libDAI executable reverses the input axes to match its first-coordinate-fastest convention and runs sum-product junction tree calibration. Its planning estimate is capped at 512 MiB. This pilot limit controls the planning estimate only. Each external process has a 30-minute timeout. A rejected plan or numerical failure leaves that source unavailable.
- Both external adapters add evidence as unary indicator factors, preserve isolated variables with unit factors and handle positive scalar factors outside the graph. A failed normalization cannot by itself prove that evidence is impossible.

### Reference selection and pilot coverage

[Input coverage](reference-coverage.json) summarizes availability for a candidate independent of all four sources. For actual scoring use `evaluation.reference_policy.for_input(input_id, candidate)` with the solver's implementation family, for example `libdai:jtree` or `pgmpy:ve`. The part before the colon is the canonical family ID. Use the same family for wrappers and variants. Reselect with `select(answers, task, candidate)` on freshly computed answers for changed evidence. The BIF file IDs cover the unobserved networks only.

The selector checks each quantity separately. Absolute discrepancies above 10⁻⁸ in any state probability or 10⁻⁶ in natural log Z quarantine that quantity. It removes the candidate's own family before selecting an answer. A verified exact result requires rational enumeration or agreement between at least two remaining exact implementations. A single other exact implementation is labeled separately. Approximate, unknown, impossible and quarantined outcomes supply no numerical value for exact scoring. Report impossible evidence separately.

| Development input | Verified exact | Single exact | Unknown | Total |
|---|---:|---:|---:|---:|
| BIF, unobserved | 2 | 0 | 0 | 2 |
| UAI MAR | 17 | 9 | 94 | 120 |
| UAI PR | 17 | 9 | 94 | 120 |
| Total | 36 | 18 | 188 | 242 |

The 242 input records cover 122 distinct model and evidence pairs. Across 30 pairwise marginal comparisons the maximum absolute difference was 1.04 × 10⁻¹⁴. Across 21 log Z comparisons it was 1.61 × 10⁻¹¹. No comparison crossed its tolerance. libDAI supplied the nine additional UAI model answers beyond the dense tuning check. Its planning limit excluded 94 models. This pilot leaves those references unresolved. These figures measure reference availability and agreement. Solver accuracy and speed are evaluated separately.

Run the integration cases with both external solvers installed using the following command. The standard suite skips an optional engine when its dependencies are absent.

```sh
PYTHONPATH=tests .venv/import-check/bin/python -B -c 'import test_oracles; test_oracles.run()'
```

## Logic and native proof benchmarks

See [Probabilistic logic and native PLN controls](LOGIC.md) for the frozen friendship rings, possible-world comparisons, translation eligibility, paired PeTTa workloads and extension-off versus extension-on proof replay.

## Second-order uncertainty

See [the uncertainty controls](UNCERTAINTY.md) for the matched scalar and posterior calculations, evidence provenance, variance checks, credible intervals and predictive calibration.

## Real-world temporal benchmarks

The [Occupancy development report](OCCUPANCY.md) covers official and chronological splits, timestamp alignment, matched sensor cutoffs, pilot forecasts and reliability plots.

## Development validation

See the [Section 11.2.9 reproduction report](VALIDATION.md) for the two clean builds, regression checks and remaining limitations before held-out scoring.
