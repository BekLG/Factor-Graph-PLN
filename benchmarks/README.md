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
