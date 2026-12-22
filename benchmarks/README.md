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
