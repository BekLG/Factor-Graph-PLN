# Reproducing the three-engine ConceptNet controls

The original [evaluation](CONCEPTNET_EVALUATION.md) remains the reference. This optional CPU study adds PeTTaChainer, a class-membership question, a filtered implication control, confidence reordering, strength perturbations and proof checks. Read the [results](CONCEPTNET_FINDINGS.md) before interpreting the acceptance counts.

## Dependencies and public inputs

Run from a clean checkout on Linux with Git, Python 3.14, SWI-Prolog with Janus, PCRE and SHA, and the SWI Unix process library. The run used Python 3.14.10, SWI 11.0.1, NumPy 2.5.5 and psutil 7.2.2. The full workflow was tested on Arch Linux x86-64 with Python 3.14.10. A separate Python 3.11 comparison covered only residual scheduling. Matplotlib 3.11.2 is needed for the figures. Choose an unused private output directory outside the repository. Allow several GiB of disk space. Keep the environment variables in this shell.

```bash
set -euo pipefail
OUT="$(mktemp -d "${TMPDIR:-/tmp}/conceptnet.XXXXXXXX")"
echo "$OUT"
python3 -m venv "$OUT/venv"
source "$OUT/venv/bin/activate"
python3 -m pip install numpy==2.5.5 psutil==7.2.2 matplotlib==3.11.2
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
swipl -q -g "use_module(library(janus)),use_module(library(pcre)),use_module(library(sha)),use_module(library(unix)),py_call(sys:version,V),writeln(V),halt"
git worktree add --detach "$OUT/base" 4fffb8916eba73d44b0090fd5c7b8b57f86997ae
export ROMAN="$OUT/comparison"
git clone --no-checkout https://github.com/Yared-Mengiste/chainer-comparison.git "$ROMAN"
git -C "$ROMAN" checkout --detach c970ac4e3f31eff7bc02b7ffe9fa3a9c929713e4
git -C "$ROMAN" submodule update --init -- chainers/roman chainers/roman-petta
export PETTA_LOAD_CACHE="$OUT/cache"
(
  cd "$ROMAN"
  sh tests/petta.sh roman chainers/roman/tests/metta/test_chainer_add_atom.metta
  sh tests/petta.sh roman chainers/roman/tests/metta/test_forward_backward_compose.metta
  sh tests/petta.sh roman tests/load_roman.metta tests/translated/roman/kb_ax-mp.metta \
     tests/translated/roman/ax_mp_facts.metta tests/roman_ax_mp.metta
)
mkdir "$OUT/inputs"
RAG=https://raw.githubusercontent.com/singnet/PLN-RAG/ea3eb5e4036fdd2d99381fc5e40624314923d3f9
for f in conceptnet_background.metta conceptnet_background.jsonl conceptnet_manifest.json
do
  curl -fL --retry 3 "$RAG/data/conceptnet/$f" -o "$OUT/inputs/$f"
done
curl -fL --retry 3 "$RAG/scripts/conceptnet/export_conceptnet.py" -o "$OUT/inputs/export_conceptnet.py"
```

The loader verifies all four [SHA-256 digests](tests/evaluation/controls/reference_run.py). The public [PLN-RAG export](https://github.com/singnet/PLN-RAG/tree/ea3eb5e4036fdd2d99381fc5e40624314923d3f9/data/conceptnet) derives from [ConceptNet](https://conceptnet.io/). Respect the source attribution and licensing terms when redistributing data. This change includes compact observations only. The vendored PLN and default PeTTa pins remain [unchanged](README.md). The separate [PeTTaChainer](https://github.com/rTreutlein/PeTTaChainer/tree/33cca3436747b94402a7f83f245c3aec43322ddf) host is [3681b9b](https://github.com/rTreutlein/PeTTa/tree/3681b9baa28d005dfbad21ad9b5d46b243b1e323). The smoke tests should show two load assertions, 17 composition assertions and a proof of bravo at STV(1, 0.9999).

## Run and recover

The source MeTTa SHA-256 is `907183e6f4634e0c6483f9bbffe14687c95d250393a392daf2625e3aafa1235c`. Use the verified download commands above. Vanilla PLN ab458c9 and PeTTa 700707a are vendored. The follow-up uses the evaluation helpers added in b88d7dd. Keep the same Python environment and ROMAN variable in each shell.

Run the self-contained checks and the optional real-engine integration tests.

```bash
python3 run.py check
python3 run.py upstream
PYTHONPATH=.:tests python3 -m unittest test_conceptnet_controls test_conceptnet_audit test_final_controls
```

Choose one fresh-run entry point. For only the original reference on the detached checkout, use `python3 tests/conceptnet_study.py reproduce "$OUT"`. This runs check, conceptnet, budgets, ranking, paths and changes and verifies the outputs. To continue from this point, run plan, pilot, freeze, resume and finish in order with the same root. For the complete study starting with a fresh destination, use the commands below. The all command includes reproduction.

```bash
python3 -u tests/conceptnet_study.py all "$OUT" --workers 4
python3 tests/conceptnet_study.py verify "$OUT" --mode all
python3 -u tests/conceptnet_followup.py pilot "$OUT"
python3 -u tests/conceptnet_followup.py resume "$OUT"
python3 tests/conceptnet_followup.py verify "$OUT"
python3 -u tests/finalize_controls.py resume "$OUT"
python3 tests/finalize_controls.py verify "$OUT"
```

Use a persistent shell such as tmux. The original matrix takes about 108 minutes on the measured Ryzen AI 7 350. Initial reproduction through reporting took about 145 minutes. The follow-up pilot ran 1,190 requests in 14.5 seconds. The first search and timing block took 230 seconds. The five-arm confirmation took 100 seconds and the confidence grid 262 seconds. Allow 20–35 minutes for a follow-up including checks, depending on system load. The original run sampled about 2.4 GiB peak across workers. The new timing workers peaked near 226 MiB each. Budget several GiB of free RAM, 4 GiB for study outputs and extra space for the runtime and dependencies. The follow-up adds about 35 MiB locally. Estimates are descriptive.

Monitor from another shell. The study uses an exclusive writer lock. The follow-up status includes completed checkpoints and the latest phase snapshot. Detailed progress is printed on stdout. Counts can include reads during a verification pass. Use execution.csv for retained calls.

```bash
python3 tests/conceptnet_study.py status "$OUT" --watch
tail -f "$OUT/events.jsonl"
python3 tests/conceptnet_followup.py status "$OUT"
python3 tests/finalize_controls.py status "$OUT"
```

The following are recovery actions for an **unsealed** run. The pause command drains active matrix batches. Resume validates markers and schedules missing or invalid work. For the follow-up, interrupt between checkpoints with Ctrl-C and rerun resume. A partial batch is disposable. Existing valid expensive shards are reused. Short controls, summaries, tests and audits can run again. A sealed study is read-only. Keep a changed configuration in a separate output root.

```bash
python3 tests/conceptnet_study.py pause "$OUT"
python3 tests/conceptnet_study.py resume "$OUT"
python3 tests/conceptnet_study.py finish "$OUT"
python3 tests/conceptnet_followup.py resume "$OUT"
```

### Validation and reporting

The original CLI defaults to shard verification. Use `--mode shards` to decode all answers and reconstruct their inputs, `artifacts` for file checksums, `provenance` for engine and plan fingerprints, `numerical` for reference checks, `receipts` for stage and test success, or `all` for the complete gate. Older sealed studies lack structured receipts. Their receipt mode must fail. The follow-up runs its own archive audit and current tests with fresh receipts. Historical success is never inferred from old logs.

Before sealing, `python3 tests/conceptnet_study.py finish "$OUT" --steps report` regenerates measurements from completed analysis. The final stage also requires receipts for verification, timing, edits, analysis and tests. The follow-up supports separate search, timing, analysis, confidence, probes, figures, archive, tests and final commands in that order after pilot. Its verify command checks the original and new ledgers, current configuration, receipts and experiment inventory. Finalization rebuilds the main numerical tables in a temporary tree and compares bytes. The manually reviewed findings are separate from generated measurements.

`followup/analysis/` contains decisions, threshold curves, paired contrasts, all 31 failures, search and proof records, ranking groups, accounting, exact worlds, sweep limits and residual discrepancies. `comparison.csv` is the matched confirmation. `timing.csv` is the exploratory grid. `followup/figures/` includes PNGs and the source CSV for each. Use the `figures` command before finalization to regenerate them. The compact [review files](conceptnet-review/) are a subset.

Immutable inputs, plans, raw outputs, analysis and figures are covered by the appropriate ledger. The follow-up also seals its receipts. Test logs are separately bound by receipt hash. Operational status, locks, activity logs and the ledger itself are excluded. Preserve the entire output tree to verify locally. The small review package omits raw shards. A successful process exit is separate from BP convergence, and a missing native proof is an abstention.

## Expanded comparisons and numerical audit

Run the last two commands of the full sequence against the same completed output root. The final stage uses a separate `finalization/` directory. Its resume command runs pilot, native, memory, analysis, tests and seal in order. Each name also works as an individual command. For an interruption before sealing, repeat resume with the same checkout and inputs. It checks batch identifiers, ordered evidence, job fingerprints and payload digests. Status gives the phase and last checkpoint count. Standard output shows per-configuration progress. Run memory alone without competing experiments.

The native pilot took .34 s for 160 evaluations after setup, the four-worker grid about 52 s and the BP controls about 20 s. Allow several minutes including fresh processes, analysis, regression and checksum verification. Results and tables occupied about 55 MiB before packaging. These are local measurements. The earlier matched latency pass remains the basis for deadlines.

* The frozen 128-task, 96-selection, 256-belief grid covers fixed-order R1 and filtered R1 on positives and judged ranking candidates. It also covers the seven constant strengths, six uniform confidences and a separate seed-0 S2/S3 reranking check. Only the matching expanded S0 R1 positives reuse the earlier expanded run. Query and seed pairs stay together under source resampling.
* `analysis/headline.csv` and `stv.csv` give five-arm summaries. See `native.csv`, `paired_queries.csv`, `contrasts.csv`, `transitions.csv`, `candidates.csv`, `ranking.csv`, `rank_pairs.csv` and `thresholds.csv` for denominators and contrasts. `memory.csv` reports fresh parent and child RSS in bytes. Each observed peak is the maximum of the two, with no summation. The repeated timings remain separate.
* The exact calculation fixes X0 true via its unary factor. Resolve the target through the saved name map. Each axis follows serialized scope order and state 1 means true. Sum products of all factors, then divide the query-true mass by total mass. Equal variables across factors share one state. Repeated axes within one factor are rejected. A bit-indexed Boolean support count and floating enumeration cross-check rational variable elimination over serialized decimals. The bound is 18 binary variables, with 14 the observed maximum. A third rational enumerator checks the critical records. The numerical comparison tolerance is 10⁻¹¹ for ordinary positive masses. Thresholds use inclusive comparisons, flagging ties and estimates within 10⁻⁸ separately. Invalid or nonfinite input fails verification.
* `selected.csv` joins the earlier sample by shard and trial. `crossed_baseline_threshold` compares estimates, including last iterates. `disagrees_with_exact_decision` requires a converged score and positive mass. An undefined posterior has no decision. `population.csv` retains original physical records. Models hash the query and sorted multiset of full scoped factors including the unary evidence. The wider set uses all physical limits, matching sorted variable scopes and query among previously converged path cases, and the first 12 clean S0 R1 examples per mapping and cycle category. Repeated inputs do not supply independent observations.
* `population_solvers.csv` records the two standard diagnostic schedules. `grid_solvers.csv` varies rates .2/.5/.8/1, 150/600/2,000 sweeps or that many writes per incidence, tolerances 10⁻⁹/10⁻¹² and initial true probabilities .2/.5/.8. Both rates weight the new proposal with the remaining weight on the old probability. Residual BP stores log messages and checks a fair turn every eight writes. Private hosts expose final messages or change initialization. No production code changes. The independent check recomputes undamped normalized targets and maximum L1 distance. `contradictions.csv` lists deletion-minimal inconsistent factor sets with original and flipped premises.
* The final ledger protects manifest, result pairs, analytical tables, figures, fixtures and test receipts with their captured output. Operational logs, lock, status, drafts and the ledger itself are excluded. Verification checks both earlier ledgers, tests and configuration, reconstructs tables and figures in a temporary directory, and compares bytes. Use the pinned plotting environment. Older snapshots remain sealed under their original code identities. The original run predates structured receipts. Its historical shard check and the follow-up archive audit are distinct from testing the new checkout.

To repeat the small numerical examples from the repository root after extraction or generation, run the following. This uses the upstream solver directly and requires no ConceptNet files.

```bash
python3 "$OUT/finalization/bp_fixtures/reproduce.py"
```

## Protocol and interpretation

* **Mask and retrieval.** The exporter mapped IsA and HasProperty to IsA, losing word senses and potentially deduplicating distinct inputs. Every JSONL statement must match its MeTTa row. The exact English templates recover 810 surviving property rows. The other relation counts are PartOf 9,250, AtLocation 5,549, UsedFor 5,238, CapableOf 2,327, HasA 563 and MadeOf 105. None becomes a taxonomic rule. The original seed, 30 anchors, six prefixes and seven larger caps are unchanged. All 1,415 held links remain masked. Each stage stores degree, IDs, a two-hop join, selected traversal and a separately timed full traversal. Gold sense, labels and eligibility never enter the engine requests.
* **Evidence.** The source has stamp 0 and STV(1,1) in implication runs. Ordered line IDs map to X0, X1, … in encounter order. Only literal IsA enters the adapter. The filtered control deletes property rows after retrieval and shares R1 results only when the ordered list is unchanged. R2 uses the same surviving inputs. Lost support is a miss. A property-template target is outside the class-paired denominator even when a class path survives.
* **Engines.** A small SWI bridge calls the functions compiled from the pinned MeTTa. Each worker forks a clean runtime for at most 48 cases, assigns distinct KB names, saves the evidence map and discards the child. PLN.Query returns its best-confidence answer after at most 12 selections, with queue arguments 10 and 100. Native Inheritance needs concept marginals which the export lacks. An isolated uniform-marginal fixture checks this dependency. BP uses STV.compile and BP.run, 150 synchronous sweeps, tolerance 1e-9 and rate 0.8. Plugin uses s and Jeffreys uses cs+(1−c)/2. R2 projects to the same conditional factors as filtered implication. Raw binary Inheritance would compile as one variable.
* **Roman.** The public compileadd and targeted query use 12 budget units, no_inverse and a CTV with the stated true branch and STV(0.02,1) false branch. This explicit branch is a modeling choice. ClassEdge facts derive Under directly and by extending Under with another ClassEdge. Both rules are scoped to the KB. The first returned answer is primary. Other answers and proof terms are retained. The cumulative expansion metric is differenced within each fork. Budget status is recorded separately. Expansions, agenda selections and BP sweeps measure different operations.
* **Perturbations.** PCG64 generates float64 arrays of length 101,296 with slot zero unused. For seeds k=0…4, S1 uses stream [k,1] on [0.7,1], S2 uses [k,2] on [0.1,0.99] for confidence and S3 uses [k,1] on [0,1] and the same S2 confidence. S0 keeps the export. The focused seven fixed strengths and two ten-seed ranges use original confidence and single integer seeds. Confidence reordering is a separate policy. Overlap repeats the original tuple, contradictions add 101,295 to its stamp, and corruption sets strength to zero after assignment. The independent source ID is preserved across representations.
* **Scoring.** The main descriptive cutoff is 0.5, alongside 0.1–0.9 and a separate 1e-8 borderline count. A missing proof, absent target or failed convergence is an abstention. The historical column applies the original proof or BP criterion with the 100 ms post-run check. Extension timing uses measured lookup plus compilation and solve. For ranking, exclude unknowns, average uniformly over ties at eight decimals and assign zero rank credit to unanswered positives. FN counts answered negative predictions on positives. End-to-end recall includes abstaining positives in the denominator. Empty precision is undefined. The 12 groups are descriptive. Source-cluster intervals use 2,000 draws with seed 1977. Repeated seeds measure sensitivity.
* **Updates.** Start without a supporting link, insert it, replace it with half strength under a fresh stamp, retract it, grow a leaf and remove it. Each state also has a fresh solve. For Roman, insertion and growth reuse a KB. Destructive edits rebuild because the wrapped proof name does not behave like a removable plain rule name. The withdrawal probe checks both forms. Stateless PLN and synchronous BP have no comparable live sensor API. A separate residual BP study seeds identical factors by ID and axis and checks every marginal after each edit. The original sensor and restoration studies remain separate.

## Output schema

`plan/source.gz` contains line ID, raw-line digest, evidence tag, exported predicate, reconstructed kind, arguments and original STV. Stage files hold case identity, ordered IDs, lookup controls, labels where applicable and interventions. `matrix.json` binds the case tables and runtime fingerprints to each arm, representation, schedule, policy and ordered case indices. Each `extensions/CCCCC-OOOO.gz` is JSON Lines for zero-based cell CCCCC and first admitted offset OOOO. Adjacent JSON markers record count, SHA-256, fingerprint, job ID, wall time and sampled memory. Each answer retains source links, symbol mapping, native return, status, score, confidence, stamps, proof flags and engine-specific traces or factor scopes. Missing observations remain null.

`analysis/` contains reference differences, cell summaries, strata, thresholds, ranked candidates, individual paths grouped by condition, paired contrasts, repeated timings, elapsed-time curves, search traces and cold/live comparisons. `report.md` is regenerated from these records. `artifacts.sha256` covers immutable local artifacts. Worker logs, environments, dependency clones, full input files and raw observations stay outside version control.
