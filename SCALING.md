# Larger graphs and streams

The existing BP.run and PLN.Query paths remain available. The optional Fast calls invoke the [Python kernels](fgscale/) through PeTTa's Janus bridge. No proof strengths, confidences or stamps are computed by these kernels.

## Measure first

Run `python3 run.py profile` to repeat the [baseline](scale-baseline.txt). Each microbenchmark times one operation on prepared arguments after warmup. Compile builds BP edges, contract computes all outgoing weights, normalize divides message vectors by their sums, lookup gathers cavity inputs, proof runs the native query with agenda tracing, and allocate builds uniform message records. These timings overlap and should not be added. The edge count is the synchronous sweep queue length. Table reads count potential entries visited per sweep, summed over output axes. Peak child RSS is a running high-water mark across child processes, including interpreter overhead.

Run `python3 run.py batch` to repeat the [batch comparison](scale-batch.txt). Both methods solve the same 12 frozen graphs and check every belief and convergence diagnostic. Median times over five warm batches were 69.051 ms for pure MeTTa and 49.293 ms for one call to the log-space kernel. Timing includes the bridge and excludes process startup. The batch shares a call and runs graphs sequentially. These small graphs do not establish a general scaling curve.

## Numerical calls

Run the following with `python3 run.py run file.metta`.

```metta
(= (Dense) ((Factor ((A 2)) (1 3)) (Factor ((A 2) (B 2)) ((0 1) (1 0)))))
(= (Compact) ((Factor ((A 2)) (1 3)) (Sparse ((A 2) (B 2)) (((0 1) 1) ((1 0) 1)))))
!(println! (Fast.run (Dense) 150 0.000000001 1))
!(println! (Fast.batch ((Compact)) 150 0.000000001 1))
!(println! (Fast.residual (Compact) 500 0.000000001 1 8))
```

All three give B a probability of 0.25. Dense inference indexes each factor occurrence separately, caches cavity products by edge, and visits each table entry once per sweep. Batch and residual calls use log arithmetic. Sparse coordinates are zero-based with omitted weights equal to zero. An absent local support returns (Unsupported). The odd-cycle example in the original tests still applies because local support cannot establish global feasibility.

The last argument to Fast.residual reserves every eighth update for the oldest eligible message. The budget counts individual updates. From Python, keep a [Residual](fgscale/residual.py) object and call `replace(factor_index, table)` followed by `run(budget, tolerance, rate, fair_every)`. Occurrence indices begin at zero. Soft changes retain messages, while changing the set of nonzero coordinates resets all messages. A different initialization can converge to a different fixed point on strongly coupled graphs.

## State and recovery

- [Store](fgscale/atomspace.py) takes a dedicated Hyperon space and a model ID. Use the event, observation, factor, proof and belief methods with monotonically increasing revisions. Pass their returned keys to downstream methods. Model publication takes a fresh ID and the list of changed parameters. [The adapter test](tests/scale_atomspace.py) shows invalidation and in-memory checkpoints. Write through the adapter so its reverse indices stay current.
- [Window](fgscale/stream.py) keeps one revisioned binary frame per positive integer tick. It maintains two separate summaries, a fixed-transition filter and a Jeffreys-prior mixture treating each frame as an independent applicable trial. Use the latter only when independence is justified. Eviction folds old frames into the boundary. Restore a preceding checkpoint for a TooLate correction. Checkpoints support JSON round trips. The sum of local discarded masses is diagnostic and is not a bound on posterior error. At a cap of three components, [30 noisy observations](tests/scale_stream.py) produced a mean error of 0.00058033 against unpruned MeTTa. Retaining eight ticks reproduced ordered replay after 2,000 out-of-order updates and checkpoint recovery.
- [Coordinator](fgscale/workers.py) partitions independent components or binds complete scenarios before dispatch. Each worker solves log-space BP. Scenario answers are conditional, with weighting left to the caller. Use a new version for changed inputs. Calls deduplicate task IDs, validate returned versions and input digests, retry failed batches once, and return results sorted by ID. Save `checkpoint()` between calls. Workers exchange JSON over standard input/output. Supply a list of command argument lists via `commands` to use other transports. Tests exercise separate local processes, including a nonzero exit, without assuming a cluster.

```python
from fgscale.workers import Coordinator, components

factors = [['Factor', [['A', 2]], [1, 3]], ['Factor', [['B', 2]], [3, 1]]]
pool = Coordinator(version=1)
answers = pool.run(components(factors, version=1), workers=2)
```
