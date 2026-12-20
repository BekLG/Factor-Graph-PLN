# Speed of the sorted BP inbox

**The sorted inbox makes `BP.run` faster with the same statuses and sweeps.** In one PeTTa process, the new `BP.run` was **1.49x** faster than the old code on the 12 benchmark cases (median paired ratio). On 24 larger graphs it was **2.19x to 15.97x** faster. The gain grows with the graph size. All **702 samples** had the same status and sweep count in both versions. The largest belief difference was **1.1e-16**.

Four earlier runs of the same plan gave **1.45x to 1.47x** on the 12 cases and **17.9x to 20.0x** on the 192-node chain. A noise check that was fixed before the data failed in those runs and in this run (see [Noise rows](#noise-rows)). See the [summary](results/inbox/summary.csv), the [individual samples](results/inbox/samples.jsonl.gz) and the [run details](results/inbox/manifest.json).

## Results on the 12 benchmark cases

Each row has 10 timed pairs. Times are medians in milliseconds. The paired ratio is the median of old/new over the pairs. "Earlier runs" gives the lowest and the highest paired ratio of the four earlier runs.

| Case | Edges | Old ms | New ms | Paired ratio | Earlier runs | Sweeps | Max belief difference |
|---|---:|---:|---:|---:|---:|---:|---:|
| Chain 11 | 5 | 2.16 | 1.84 | **1.16** | 1.17–1.18 | 18 | 0 |
| Chain 23 | 5 | 1.88 | 1.60 | **1.18** | 1.15–1.18 | 16 | 0 |
| Chain 47 | 5 | 1.89 | 1.61 | **1.18** | 1.14–1.20 | 16 | 0 |
| Diamond 11 | 9 | 13.31 | 8.81 | **1.51** | 1.50–1.51 | 53 | 0 |
| Diamond 23 | 9 | 5.21 | 3.37 | **1.55** | 1.49–1.50 | 31 | 0 |
| Diamond 47 | 9 | 5.55 | 3.79 | **1.47** | 1.49–1.51 | 37 | 0 |
| Ring 11 | 7 | 11.49 | 7.66 | **1.57** | 1.41–1.43 | 93 | 0 |
| Ring 23 | 7 | 4.23 | 2.98 | **1.38** | 1.40–1.41 | 36 | 0 |
| Ring 47 | 7 | 4.96 | 3.51 | **1.42** | 1.40–1.42 | 46 | 0 |
| Two loops 11 | 11 | 7.14 | 4.24 | **1.69** | 1.68–1.73 | 34 | 0 |
| Two loops 23 | 11 | 6.77 | 3.99 | **1.70** | 1.70–1.72 | 27 | 0 |
| Two loops 47 | 11 | 8.33 | 4.90 | **1.69** | 1.70–1.74 | 30 | 0 |

The median paired ratio over the 12 cases is 1.489. The earlier runs gave 1.458, 1.460, 1.452 and 1.466. The gain is smallest on the chains (5 edges, 1.16–1.18x) and largest on the two-loop graphs (11 edges, 1.69–1.70x). The old and new result text is byte-identical in all 22 samples of each case.

## Results on larger graphs

Each row has 6 timed pairs. [How the comparison works](#how-the-comparison-works) describes the graphs.

| Family | Graph | Nodes | Edges | Old ms | New ms | Paired ratio | Earlier runs | Sweeps | Max belief difference |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Chain | chain24 | 24 | 47 | 129.4 | 35.4 | **3.64** | 3.59–3.67 | 40 | 0 |
| Chain | chain48 | 48 | 95 | 581.3 | 90.0 | **6.28** | 6.07–6.18 | 55 | 0 |
| Chain | chain96 | 96 | 191 | 2077.9 | 206.7 | **9.95** | 9.79–10.28 | 51 | 0 |
| Chain | chain192 | 192 | 383 | 9050.4 | 539.4 | **15.97** | 17.92–19.99 | 57 | 0 |
| Ring | ring24 | 24 | 49 | 190.6 | 59.2 | **3.22** | 3.69–3.97 | 55 | 0 |
| Ring | ring48 | 48 | 97 | 391.9 | 59.2 | **6.49** | 6.08–6.38 | 51 | 0 |
| Ring | ring96 | 96 | 193 | 2096.9 | 206.8 | **10.10** | 9.55–10.15 | 49 | 0 |
| Grid | grid3x3 | 9 | 25 | 33.4 | 13.7 | **2.43** | 2.29–2.45 | 29 | 0 |
| Grid | grid4x4 | 16 | 49 | 111.5 | 29.2 | **3.78** | 3.70–3.74 | 31 | 0 |
| Grid | grid5x5 | 25 | 81 | 320.9 | 66.3 | **4.86** | 5.51–5.82 | 37 | 1.1e-16 |
| Grid | grid6x6 | 36 | 121 | 324.4 | 42.3 | **7.62** | 7.53–8.03 | 29 | 0 |
| Tree | tree15 | 15 | 29 | 17.0 | 6.9 | **2.49** | 2.49–2.55 | 20 | 0 |
| Tree | tree31 | 31 | 61 | 67.7 | 16.4 | **4.09** | 3.99–4.12 | 21 | 0 |
| Tree | tree63 | 63 | 125 | 436.1 | 59.6 | **7.31** | 7.19–7.49 | 23 | 0 |
| Star | star8 | 9 | 17 | 11.0 | 5.0 | **2.19** | 2.17–2.20 | 15 | 0 |
| Star | star16 | 17 | 33 | 35.2 | 10.4 | **3.37** | 3.43–3.54 | 16 | 0 |
| Star | star32 | 33 | 65 | 116.9 | 20.4 | **5.74** | 5.64–5.78 | 15 | 0 |
| Star | star32in | 33 | 65 | 93.3 | 13.4 | **5.95** | 5.72–6.27 | 15 | 0 |
| Loopy | loopy12s1 | 12 | 37 | 33.5 | 10.7 | **3.09** | 2.57–3.34 | 22 | 3.5e-18 |
| Loopy | loopy12s2 | 12 | 37 | 39.9 | 12.8 | **3.10** | 3.08–3.22 | 24 | 2.2e-19 |
| Loopy | loopy24s1 | 24 | 73 | 188.4 | 36.3 | **5.11** | 4.90–5.03 | 31 | 4.3e-19 |
| Loopy | loopy24s2 | 24 | 73 | 186.5 | 36.3 | **5.16** | 4.92–5.11 | 23 | 1.7e-18 |
| Loopy | loopy48s1 | 48 | 145 | 585.5 | 66.9 | **8.76** | 7.70–9.01 | 23 | 0 |
| Loopy | loopy48s2 | 48 | 145 | 538.3 | 69.5 | **8.17** | 8.55–8.71 | 24 | 2.2e-19 |

| Family | Graphs | Median paired ratio | Lowest | Earlier family medians |
|---|---:|---:|---:|---:|
| Chain | 4 | 8.11 | 3.64 | 7.94–8.22 |
| Ring | 3 | 6.49 | 3.22 | 6.08–6.38 |
| Grid | 4 | 4.32 | 2.43 | 4.63–4.76 |
| Tree | 3 | 4.09 | 2.49 | 3.99–4.12 |
| Star | 4 | 4.56 | 2.19 | 4.57–4.61 |
| Loopy | 6 | 5.13 | 3.09 | 4.92–5.02 |

Every graph was faster in every run. The ratio grows with the edge count: about 2.2x at 17 edges, 10x at 191 edges and 16x at 383 edges. Some ratios of this run are outside the earlier ranges. Examples are chain192 (15.97, earlier 17.92–19.99), ring24 (3.22, earlier 3.69–3.97) and grid5x5 (4.86, earlier 5.51–5.82). The absolute times also change between runs: the old chain192 took 9.05 s here and 6.25–8.70 s before.

30 of the 36 graphs gave byte-identical result text. grid5x5 and five loopy graphs differ in the last bits only. The earlier runs show the same graphs with the same differences.

## Noise rows

A noise row runs the same code in both slots. Its paired ratio shows the bias and the noise of the measurement. A value near 1 is good.

| Arms | Graph | Pairs | A ms | B ms | Paired ratio | Earlier runs, in order |
|---|---|---:|---:|---:|---:|---|
| Old/Old | two_loops_11 | 10 | 9.83 | 9.80 | **1.001** | 0.999, 0.972, 1.006, 1.001 |
| New/New | two_loops_11 | 10 | 5.75 | 5.76 | **0.997** | 1.004, 1.002, 0.998, 1.001 |
| Old/Old | ring48 | 6 | 774.09 | 811.89 | **0.946** | 1.011, 1.178, 0.976, 1.043 |
| New/New | ring48 | 6 | 122.48 | 104.63 | **0.985** | 1.005, 1.050, 0.988, 0.998 |
| Old/Old | chain96 | 6 | 1888.71 | 2195.33 | **0.932** | 1.004, 0.953, 0.960, 1.165 |
| New/New | chain96 | 6 | 211.08 | 211.38 | **0.998** | 1.039, 0.933, 1.010, 1.001 |

**The noise check failed.** The earlier runs fixed a rule before the data: all same-arm noise values must be inside 0.95–1.05. The rule failed in both earlier measurements. The first measurement (two runs) had two values outside: Old/Old ring48 1.178 and New/New chain96 0.933. The repeat (two runs) had one value outside: Old/Old chain96 1.165. This run has two values outside: Old/Old ring48 0.946 and Old/Old chain96 0.932. The speed ratio and the result identity passed in all five runs.

The noise is largest for the old code on large graphs. In this run, single Old/Old chain96 pairs went from 0.63 to 1.12. On two_loops_11, which has the size of the benchmark cases, the ten paired values of the five runs were inside 0.97–1.01. The smallest gain on a larger graph (2.19x) is much larger than the largest noise value (1.178).

## Why it is faster

`BP.run` repeats sweeps. A sweep updates the message on each edge. For one edge, BP needs a cavity for each variable in the factor's scope. A cavity is the product of all messages to that variable, without the message from this factor.

Before the change, `BP.inputs` found each cavity with a scan of the full message list. A factor with k variables has k edges, and each edge computed k cavities. Thus one sweep cost about edges × scope size × messages. With one message per edge, this cost grows with the square of the edge count.

Now one call of [BP.inputs](src/bp.metta) gives the cavities of all edges of a sweep:

1. `BP.tag` tags each message with its edge position.
2. `sort-atom` sorts the tags by variable name, then by position. The messages to one variable are now adjacent. This is one inbox for each variable.
3. `BP.exclude` walks each inbox one time. On the way down it multiplies the earlier messages (prefix). On the way back it multiplies the later messages (suffix).
4. The cavity of a message is prefix × suffix. No step divides, so a hard zero needs no special case.
5. A second `sort-atom` puts the cavities back in edge order. `BP.share` gives each edge the cavities of its factor's scope.

The two sorts cost about edges × log(edges). The other steps are linear in the edge count.

The next table divides the median time of the chain graphs by the sweeps and the arcs. The value also contains one `BP.read` call and the setup of each run.

| Graph | Arcs | Sweeps | Old µs per sweep per arc | New µs per sweep per arc |
|---|---:|---:|---:|---:|
| chain24 | 23 | 40 | 140.7 | 38.5 |
| chain48 | 47 | 55 | 224.9 | 34.8 |
| chain96 | 95 | 51 | 428.9 | 42.7 |
| chain192 | 191 | 57 | 831.3 | 49.5 |

The old cost per arc almost doubles when the arcs double. The new cost stays near 35–50 µs. An earlier measurement of this change on other seeded chains and rings shows the same pattern.

| Graph | Arcs | Sweeps | Old µs per sweep per arc | New µs per sweep per arc |
|---|---:|---:|---:|---:|
| chain12 | 11 | 30 | 80.5 | 36.1 |
| ring12 | 12 | 62 | 86.9 | 36.7 |
| chain24 | 23 | 39 | 140.5 | 40.9 |
| chain48 | 47 | 48 | 265.0 | 41.2 |
| ring48 | 48 | 54 | 269.0 | 40.5 |
| chain96 | 95 | 48 | 470.2 | 43.3 |

`python3 run.py profile` times the steps of one sweep on four benchmark cases. Its lookup column gathers the cavity inputs of all edges. Without pinning, all columns of one run changed by up to about 2x from one process to the next. This machine has performance and efficiency cores. Thus we pinned each run to one performance core with `taskset -c 2` and ran 5 alternating pairs of the old and the new code. Even then, some runs were about 2x slower in all columns. The table gives the median of the 5 runs in microseconds per call. Each run gives the mean of 50 calls after warmup. The [raw output](results/inbox/profile.txt) has all 10 runs.

| Case | Edges | Old lookup µs | New lookup µs | Old / new | Old contract µs | New contract µs |
|---|---:|---:|---:|---:|---:|---:|
| chain_11 | 5 | 32.28 | 19.30 | 1.67 | 14.28 | 14.34 |
| ring_11 | 7 | 56.85 | 26.21 | 2.17 | 20.25 | 20.37 |
| diamond_11 | 9 | 79.49 | 34.88 | 2.28 | 25.47 | 28.03 |
| two_loops_11 | 11 | 116.62 | 40.87 | 2.85 | 31.13 | 33.54 |

The lookup step is 1.67x to 2.85x faster, and the gain grows with the edge count. The contract step, which the change does not touch, differs by at most 1.10x. The lookup step is only a part of a sweep. Thus chain_11 gains 1.67x in lookup but 1.16x in `BP.run`. The [baseline](scale-baseline.txt) is from another machine and does not change.

## Where the idea comes from

MOSES-MORK (iCog-Labs-Dev/MOSES-MORK) collects the messages of each node in an inbox in one pass. In `FactorGraph_EDA/beta_bp.py`, `run_evidence_propagation` makes an empty inbox for each node at the start of a step. Then each factor adds its message to the inbox of its destination. There the messages are Beta evidence counts, so they add.

Here the messages are vectors that multiply, and each edge needs the product without its own message. Prefix and suffix products give this product without division. The [indexed Python kernel](fgscale/indexed.py) of this repository uses the same prefix and suffix order.

## How the comparison works

The [inbox harness](tests/evaluation/inbox.py) gets the old code with `git show REV:src/bp.metta` and renames each `BP.` to `Old.`. It loads this file next to the current code in one PeTTa process. It stops if an old definition does not start with `BP.`, or if a current module uses an `Old.` name.

- Each graph and comparison runs in its own PeTTa process. chain192 uses two processes of three pairs, because run.py stops each PeTTa process after 180 s. The earlier runs put several graphs in one process.
- In each process, each arm gets one warmup (A, then B). Then the timed pairs alternate: odd pairs run A then B, even pairs run B then A. A is the old code and B is the new code.
- PeTTa's `current-time` measures one `BP.run` call. Startup, program loading and printing are not in the time.
- The paired ratio is the median of old/new over the timed pairs. [summary.csv](results/inbox/summary.csv) also gives the ratio of the medians.
- The noise rows put the same code in both slots: Old/Old and New/New on two_loops_11 (10 pairs), ring48 and chain96 (6 pairs each).
- Each sample, warmups included, is compared with the first sample of its row. The status, the sweeps and the variables must be the same, and each belief must be within 1e-12. If one sample differs, the command fails.
- All runs use the benchmark arguments: at most 150 sweeps, tolerance 1e-9 and rate 0.8.

The 12 cases are the factor lists of `problem` in [tests/benchmark.py](tests/benchmark.py): chain, diamond, ring and two loops, with seeds 11, 23 and 47. The 24 larger graphs use binary variables A1 to An. A1 has the unary factor (1−p p). Each arc X → Y has the factor ((0.98 0.02) (1−t t)). As in the benchmark, p = randint(30, 70)/100 and t = randint(35, 85)/100. The seed of each graph is `Random("speed-<graph name>")`.

| Family | Graphs | Arcs |
|---|---|---|
| Chain | 24, 48, 96 and 192 nodes | A1 → A2 → … → An |
| Ring | 24, 48 and 96 nodes | the chain and An → A1 |
| Grid | 3x3 to 6x6 | to the right and down, row by row |
| Tree | balanced binary, 15, 31 and 63 nodes | parent → child |
| Star | center A1 with 8, 16 and 32 leaves; star32in | center → leaf; star32in has leaf → center |
| Loopy | 12, 24 and 48 nodes, seeds s1 and s2 | a random recursive spanning tree, then distinct random arcs up to 1.5 arcs per node |

## Reproduction and limits

Run these commands from the repository root. Give another output folder to keep the recorded results.

```sh
python3 run.py inbox                              # writes results/inbox
python3 run.py inbox /tmp/inbox --rev <revision>  # another folder and another old revision
taskset -c 2 python3 run.py profile                 # one core, as for results/inbox/profile.txt
```

- The default old revision is `d464aa8fa53956620b3d715bd607ae475a6bf25d`. It is the last main commit before the change, so it stays valid after the merge. `--rev` takes another git revision. Its `src/bp.metta` must define only `BP.` names.
- The command needs the git history. It does not work in a copy without `.git`.
- This run used the vendored PeTTa on SWI-Prolog 11.0.0 for x86_64-linux. The machine had 22 CPUs and other work. The 1-minute load average was 4.90 at the start and 5.46 at the end. The run took about 210 s.
- The other evaluations of this repository ran on SWI-Prolog 9.2.9 for x86_64-darwin. Do not compare their absolute times with these times.
- Absolute times changed up to about 3x between runs. The inbox runs were not pinned to a core. In the profile runs, unpinned processes changed by up to about 2x in all columns. The paired ratios are more stable. Single pairs on large graphs still vary much (see [Noise rows](#noise-rows)).
- All timed graphs have binary variables and pairwise factors. No graph had high-arity factors or hubs with many messages. Their speed was not measured.
- The last bits of `BP.run` and `BP.trace` can change on a variable with 4 or more messages. The old code multiplied (a·b)·c and prefix × suffix gives a·(b·c). The largest difference in earlier probes was 8.9e-16 (`BP.trace` on a hub with 6 messages). Sweeps and statuses did not change.
- `BP.sweep` now needs its messages in edge order, one message for each edge. `BP.loop` gives this order. `Schedule.step (Resume ...)` takes the messages from its caller, so the caller must keep this order.
- A variable name with two cardinalities, for example (A 2) and (A 3), now gives no result in `Schedule`. Before, `Schedule` treated them as two variables. `BP.run` rejects this input in both versions.
