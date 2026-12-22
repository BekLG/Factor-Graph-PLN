# Probabilistic logic and native PLN controls

Run `.venv/import-check/bin/python datasets.py logic` with the verified cache and the environment in [the benchmark guide](README.md). [logic.json](logic.json) identifies the unchanged tutorial program by its SHA-256 and records its ground facts, choices and queries. [rings.jsonl](rings.jsonl) records 30 PCG64 edge draws per size. Regenerate each program with `ring_program(record, program)`. The stable primitive identifier consists of the record ID and ground atom, including ordered arguments. Derived rings reuse the public stress, influence and asthma rules. They are workloads for later runs.

## Native semantics

Only explicitly authored premises supply native STVs. In [premises.py](../tests/evaluation/premises.py), a singleton names a fact and a pair names a directed implication. Each premise carries strength, confidence, primitive evidence ID, context and tick. Context Lab and tick 0 identify the isolated snapshot. The native sentence contains the term, STV and original stamp. Never mix snapshots in one query.

For an antecedent of strength p and confidence c and implication of strength q and confidence d, the pinned modus ponens rule returns strength pq + 0.02(1−p) and confidence pqcd. This strength has a forward binary conditional interpretation when the other conditional row is exactly 0.02. A ProbLog rule requiring its antecedent has zero support when that antecedent is false. The ordinary ProbLog chain therefore has different semantics. Multiple proofs sharing a switch cannot be treated as independent reports or combined by adding their probabilities.

A probability or a Markov weight provides no native confidence, sample count or evidence provenance. The native controls use authored confidence without claiming a trial-count interpretation. A graph posterior is never inserted as another native observation.
