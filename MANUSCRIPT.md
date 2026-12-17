# Running the manuscript algorithms

Use `python3 run.py run file.metta` with the expressions below. The modules use immutable MeTTa records. Save returned snapshots explicitly between calls. They do not connect to a persistent AtomSpace. The tests linked below include input records and expected values.

```metta
!(println! (Proof.run
  ((a (Leaf (Sentence ((At Lab 1 A) (stv 0.6 0.5)) (1))))
   (b (Leaf (Sentence ((Predict Lab A B 2) (stv 0.8 0.75)) (2))))
   (c (MP a b))) c))
!(println! (Policy.sequence 1 1 1 0.5 (0 1 2)
  ((Factor ((1 2) (2 2)) ((1 2) (3 4))))))
```

The proof yields a sentence at tick 3 with STV (0.488, 0.18) and stamp (1 2). The trajectory calculation gives probability 22/31 at tick 2. It integrates a common Beta(1,1) persistence parameter and applies a single joint sensor table to the two later states.

## Proof and graph inputs

1. [Proof.run](tests/test_proof.py) accepts a list of unique ID and node pairs plus a root ID. Nodes are Leaf, Neg, MP, Rev or a binary application of (TD a b c) with three aligned marginal STVs. Pass an earlier Evaluation as the last argument to Proof.eval to reuse results on an identical DAG.
2. [Ground.run](tests/test_grounding.py) takes a frozen list of Arc and Obs records, query ID, context, inclusive tick bounds, version and expansion budget. Supply candidate bindings with distinct entity/time IDs. It follows incident factors in both directions. OpenBoundary means that unexplored neighbors remain. Support checks are local to each factor.
3. [Infer.run](tests/test_scenarios.py) takes factors, query ID, state index, hard observations, Prior or Posterior and weighted cases. Each Param key refers to a complete table shared across axes of matching cardinality. Prior weights include the evidence update. Posterior weights already incorporate it. Moments contains the mean, between-case variance, normalized weights and effective sample size.
4. [TD.run](tests/test_deduction.py) takes two original predictive sentences, start tick, left and right units and a map from timed atoms to STVs. The middle term must match in full. Include required actions explicitly. Missing marginal pairs return Deferred.
5. [Ledger.put](tests/test_ledger.py) starts from (Ledger 0 () ()), a rule key and a Row. One primitive ID has one current owner. Ledger.drop retracts it. Ledger.read rebuilds a rule from an empty prior graph and its current rows. The dirty list identifies rules affected by the most recent change.

## Time, scheduling and learning

6. [Replay.solve](tests/test_replay.py) takes a WindowState, Checkpoint, final tick and query tick. The checkpoint stores scenario masses, conditional initial rows and transition tables. Use normalized rows and clock probabilities. Retain only observations outside the checkpoint in the window. Rebuild from a checkpoint no later than the earliest change. WiderReplay requests a boundary covering all affected ticks.
7. [Schedule.run](tests/test_schedule.py) takes a Queue, current version, turn limit, seconds and retained atom budget. Resume the queue returned inside Paused. Versions are caller supplied. Checks occur between whole proof and synchronous sweep jobs. Time and memory limits are cooperative and exclude transient work within a turn.
8. [Learn.run](tests/test_learning.py) takes labeled TrialData, validation and test start ticks, current model and maximum held-out Brier loss. It compares pooled and per-template Beta rows with symmetric prior shapes 0.5 and 2. Candidate names come from training examples. It drops earlier observations sharing an episode, source or ID with later splits. Publication returns a new version with empty caches.
9. [Law.run](tests/test_proof_law.py) takes a DAG, root ID and joint distribution of leaf overrides. Supply nonnegative masses summing to one. Each assignment keeps native stamps and gets a fresh cache. The native answer remains separate from the distribution over STVs and failure states.
10. [Policy.sequence](tests/test_policy.py) enumerates binary trajectories in tick-list order. Use short windows and nonnegative joint sensor likelihoods. Policy.plan takes weighted pairs of action reliabilities. Policy.repeat computes the second moment of a shared Beta parameter. Policy.sensor corrects calibrated classifier odds for training prevalence under unchanged class-conditional likelihoods.

These are finite reference implementations. Dense projections, path enumeration and unscaled probability products limit window length and numerical range.
