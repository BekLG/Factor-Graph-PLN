# External benchmark inventory

Run from the repository root with Python 3.9+ and curl.

```sh
python3 datasets.py fetch
python3 datasets.py verify
```

Both commands accept `--cache PATH` (default `.datasets/`, ignored by Git). Fetch downloads missing files over HTTPS, checks SHA-256 before atomic installation and verifies cache hits. Verify works offline and fails on missing files. A mismatch stops the command. Inspect the upstream change before updating [sources.json](sources.json). Use a fresh cache directory to retry an altered local copy. The snapshot date and hash identify unversioned sources. For the ProbLog tutorial we pin both the full HTML and the unescaped cyclic example without surrounding markup.

The catalog records attribution and source terms. The [UCI Occupancy archive](https://doi.org/10.24432/C5X01N) is CC BY 4.0. We found no explicit file-level grant on the linked [bnlearn](https://www.bnlearn.com/bnrepository/), [UAI](https://uaicompetition.github.io/uci-2022/results/benchmarks/) or [ProbLog](https://dtai.cs.kuleuven.be/problog/tutorial/tutslides/02_more.html) catalog pages. Check the upstream terms before redistribution. Raw downloads stay local.
