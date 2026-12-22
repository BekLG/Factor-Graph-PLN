# Probabilistic logic and native PLN controls

Run `.venv/import-check/bin/python datasets.py logic` with the verified cache and the environment in [the benchmark guide](README.md). [logic.json](logic.json) identifies the unchanged tutorial program by its SHA-256 and records its ground facts, choices and queries. [rings.jsonl](rings.jsonl) records 30 PCG64 edge draws per size. Regenerate each program with `ring_program(record, program)`. The stable primitive identifier consists of the record ID and ground atom, including ordered arguments. Derived rings reuse the public stress, influence and asthma rules. They are workloads for later runs.

## Native semantics

Only explicitly authored premises supply native STVs. In [premises.py](../tests/evaluation/premises.py), a singleton names a fact and a pair names a directed implication. Each premise carries strength, confidence, primitive evidence ID, context and tick. Context Lab and tick 0 identify the isolated snapshot. The native sentence contains the term, STV and original stamp. Never mix snapshots in one query.

For an antecedent of strength p and confidence c and implication of strength q and confidence d, the pinned modus ponens rule returns strength pq + 0.02(1−p) and confidence pqcd. This strength has a forward binary conditional interpretation when the other conditional row is exactly 0.02. A ProbLog rule requiring its antecedent has zero support when that antecedent is false. The ordinary ProbLog chain therefore has different semantics. Multiple proofs sharing a switch cannot be treated as independent reports or combined by adding their probabilities.

A probability or a Markov weight provides no native confidence, sample count or evidence provenance. The native controls use authored confidence without claiming a trial-count interpretation. A graph posterior is never inserted as another native observation.

## Vanilla comparison eligibility

The [adapter](../tests/evaluation/translation.py) checks a proposed mapping against a separate, explicitly authored premise list. It never creates confidence or stamp values. All native symbols refer to a single context and tick. Index 1 denotes the event being queried. A missing premise list, incompatible strength, repeated primitive stamp, mixed snapshot or unsupported structure excludes the request with a reason.

| Input | Admitted mapping | Exclusions |
|---|---|---|
| BIF | Binary root X0 and child X1 in declaration order. The root premise carries P(X0=1). The implication carries P(X1=1 given X0=1). The false row must give .02. Query X1. A root observation replaces the prior with an authored hard fact for that state. | Reverse conditioning, other conditional rows, multistate variables and larger graphs |
| UAI MAR | One unobserved binary variable with one unary potential. Match its normalized state-1 mass to an authored X0 fact and query X0. | Interacting factors, observations and zero mass |
| UAI PR | None | Native PLN has no log partition query |
| ProbLog | One direct ground Bernoulli choice matched to an authored X0 fact and queried directly | Combining proofs, recursion and ordinary conditional implications |

Only strength is comparable to a state probability here. Native confidence and provenance are checked separately. All public inputs lacking authored metadata remain in the coverage denominator. Tiny positive controls establish compatibility on the specified subset only.

The development controls use a binary rain-to-flood model with prior .6 and conditional strengths .02 and .8, a unary Markov potential [2,3] and a direct Bernoulli fact. The separate authored premises supply confidence .5 on the prior, .75 on the implication and 1 on each hard observation. For observed false the graph gives .02 while the MP confidence is zero. The pinned query selects only candidates above zero confidence, so this is a native abstention. Keep the case in coverage and exclude it from paired numerical errors.

## Development results

```sh
.venv/import-check/bin/python datasets.py logic
python3 run.py logic
python3 run.py logic-replay
python3 run.py logic-replay /tmp/replay-october --petta vendor/PeTTa-October
```

The first command checks the public program and six small derived programs. [World comparisons](worlds.json) enumerate independent switches upstream of each query in the compiled graph. ProbLog parses the original text independently. The maximum absolute difference across 28 public and seven derived query answers was 1.11 × 10⁻¹⁶. The shared diamond gives .564 because its two paths share the same root. Repeating a .6 choice gives .6, whereas the union of two independent .6 choices gives .84. The 150 rings are generated inputs only.

### Paired probability controls

[Paired requests](logic-pairs.json) record both methods on the same five authored controls. Two BIF sequences each run fresh, warm, observation addition and retraction. MAR and ProbLog each run fresh and warm. The graph arm uses exact MeTTa variable elimination. Native PLN uses 12 selections with task and belief limits of 10 and 100. Both arms receive identical per-sequence seed identifiers and a 100 ms elapsed-time threshold per request. The algorithms are deterministic. The harness flags a timeout after execution. Its process limit is 180 seconds per batch.

Translation time covers eligibility checks. Preparation covers generating the PeTTa expression, including projection for the graph arm. Query time uses the PeTTa clock and excludes process startup. Each arm executes its sequence in a single process. Updates rebuild the request and warm calls repeat it. This does not measure a persistent incremental cache.

| Pilot outcome | Native PLN | Factor graph |
|---|---:|---:|
| Answers | 11/12 | 12/12 |
| Abstentions | 1 | 0 |
| Timeouts | 0 | 0 |

The 11 paired results agreed with rational enumeration to 10⁻¹⁰. Repeated requests are dependent. No speed ranking follows from these timings. The separate eligibility ledger lists all 243 included public development inputs and groups the derived rings by exclusion reason. None supplies native premise metadata. These control results cannot establish performance on the excluded datasets.

### Native proof preservation

[Native replay](logic-replay.json) records the pinned source hashes, agenda, retrieved premises, context, tick, STVs and raw and canonical stamps with the extension absent and present. PeTTa prints the selected agenda. For each returned proof the harness reconstructs an ordered witness using disjoint parent stamps and selected sentences. It submits every reconstructed MP or revision step to the native rule operator in each configuration. These witnesses establish reproducible derivations on the controlled fixtures. They do not expose every internal rule attempt.

Of ten controls, five returned proofs in each arm. All five matched exactly. The remaining controls cover two unsupported goals (including a retracted fact), an overlapping stamp, a deliberately filtered rule and an exhausted agenda. A repeated primitive ID left confidence at .18. Independent IDs with equal truth values allowed revision and gave .24. The default and October PeTTa replays agreed on every recorded field except the runtime hash.
