# Section 11.2.9 development validation

**Result** — 22 of 23 artifacts matched byte for byte in both builds and against the repository. Only the elapsed times in `logic-pairs.json` varied. Both builds reproduced the same proof records on default and October PeTTa. No unexplained differences remained.
The [comparison ledger](validation.json) records two fresh builds against the checked-in fixtures and against each other. This exercise checks development results and workload construction. It does not run solvers on the held-out split.

## Reproduce

From the repository root, fetch the pinned inputs with `python3 datasets.py fetch` if the cache is absent. Follow the [Python 3.11 setup](README.md#independent-checks) and [libDAI build instructions](README.md#independent-development-references). Use both vendored PeTTa runtimes and the project's SWI-Prolog setup.

```sh
.venv/import-check/bin/python -m pip install -r benchmarks/requirements-reference.txt -r benchmarks/requirements-occupancy.txt -r benchmarks/requirements-uncertainty.txt
python3 run.py check
python3 run.py test
.venv/import-check/bin/python run.py check
.venv/import-check/bin/python tests/reproduce.py
```

The last command writes `benchmarks/validation.json`. Use `--output` to write a separate ledger, `--cache` for another source cache or `--work` with a new directory outside the checkout to retain the builds. Both builds share the verified downloads, Python environment and compiled libDAI executable. Each starts with only the source inventory in its benchmark directory. Later stages consume the regenerated manifests and reference answers.

The ledger compares bytes first. For gzip files it also checks the decompressed bytes. For paired logic requests it allows variation in finite, nonnegative translation, preparation and query times only. No tolerance is applied to changes in answers. The replay check requires distinct runtime hashes and equality of every other field. A failed command, replay mismatch, missing artifact or unexplained change fails the run.

## Regression coverage

The standard checks exercise native STVs and stamps, equal means with different uncertainty, and the following failure paths.

- A sleeping worker and a memory-intensive worker must be terminated. Recovery retains the failed attempt and retries only the identical eligible infrastructure failure. Completed jobs are skipped.
- A failed or partial solver run counts as an unsuccessful repetition. A missing independent reference is reported separately. Missing adapters block a paired estimate.
- MAR success requires mean total variation at most 0.01 in at least three of five repetitions. Evidence variants are averaged within models. Intervals use 10,000 paired family bootstrap draws, falling back to model IDs when families are unavailable. Fewer than ten clusters yield point estimates and a range only.

## Limits before Section 11.3

- [Independent references](README.md#reference-selection-and-pilot-coverage) cover 242 development records representing 122 distinct model and evidence pairs. Of these records, 36 have verified exact answers, 18 have a single exact source and 188 remain unknown. Maximum absolute differences were 1.04 × 10⁻¹⁴ across 30 marginal comparisons and 1.61 × 10⁻¹¹ across 21 log partition comparisons. All were within tolerance. The [Pedigree_11 factor 10 discrepancy](README.md#independent-checks) still rules out pyAgrum as the UAI cross-check. The importer uses pyGMs for UAI and pyAgrum for BIF.
- [Native PLN](LOGIC.md) answered 11 of 12 authored requests. The graph solver answered all 12. A false antecedent yielded zero confidence and native abstention. All 11 shared answers agreed with enumeration. The 243 public development inputs lack the metadata required for this comparison. Of ten replay controls, five produced matching proofs and the other five reproduced their expected non-answer outcomes.
- [Occupancy](OCCUPANCY.md) timestamps fluctuate by a second. The strict raw clock yields no eligible 5- or 15-minute forecasts. Advancing timestamps ending in :59 by one second is a sensitivity analysis. Freeze the clock rule before final scoring.
- The macOS watchdog checks cover one process with sampled resident memory. Whole-process-tree enforcement of the 120-second and 4 GiB limits still needs validation on Linux with cgroups. The isolated production runner and held-out scoring remain pending.
