# ConceptNet recovery, cost and sense discrimination

**The default native search missed 31 supported targets. A larger task queue, step budget and belief buffer recovered every one.** This closes the positive recovery gap on the 1,200 original cap-128 queries. Expanded PLN had the lowest measured mean cost among the configurations with full recovery. Default PLN answered more within 5 ms. Neither result establishes better reasoning accuracy.

**Strength and confidence affect different parts of the pipeline.** On simultaneous perturbation, Jeffreys still returned 1,200 marginals but accepted only 41.4 on average. Default PLN returned 1,067.2 proofs and accepted 162.8. Expanded PLN returned 1,199.8 and accepted 182. Filtering’s 13 extra class-eligible proofs at default capacity disappeared with expanded search. All arms accepted competing senses. Jeffreys ranked intended answers higher on average across just 12 groups.

**Convergence alone can be misleading.** In a selected diagnostic sample, residual BP disagreed with three of 18 defined exact decisions. Six additional records had no normalized posterior, despite residual convergence on all six. This concerns path stress tests, separate from the positive comparison.

### At a glance

| Measure | PLN default | PLN expanded | FG Jeffreys | FG Plugin | PeTTaChainer |
|---|---:|---:|---:|---:|---:|
| Original accepted | 1169 | 1200 | 1200 | 1200 | 1200 |
| Filtered accepted | 1168 | 1180 | 1180 | 1180 | 1180 |
| Strength varied | 1070 | 1199.6 | 1187 | 1199.6 | 1199.6 |
| Confidence varied | 1059.4 | 1199.6 | 891.8 | 1200 | 1200 |
| Both varied | 162.8 | 182 | 41.4 | 174.4 | 176.6 |
| Both varied, returned | 1067.2 | 1199.8 | 1200 | 1200 | 1200 |
| Precision | 0.500 | 0.500 | 0.500 | 0.500 | 0.500 |
| Expected MRR | 0.708 | 0.750 | 0.854 | 0.750 | 0.750 |
| Median ms | 2.56 | 2.35 | 6.33 | 6.60 | 32.88 |
| Mean ms | 2.74 | 3.52 | 8.53 | 8.78 | 35.52 |
| P95 ms | 4.35 | 10.02 | 18.90 | 19.04 | 48.95 |
| Within 5 ms | 1157 | 1005 | 365 | 318 | 0 |
| Within 100 ms | 1169 | 1200 | 1200 | 1200 | 1192 |
| Peak sampled MiB | 17.39 | 17.54 | 31.41 | 30.83 | 225.93 |

[Measured inputs](conceptnet-review/headline.csv) use 1,200 positives, cutoff ≥ .5 and five paired seeds for perturbations. Precision and MRR use the separate 36-candidate challenge. Deadlines use the original matched warm pass. Native memory uses six fresh processes. Other peaks come from the matched pass.

These are reviewed observations. The [runner and reproduction guide](CONCEPTNET_CONTROLS.md) describe the machine-generated tables, figures and verification procedures. The original five modes and production solvers are unchanged.

## 1. Reproduction and upstream scope

We first ran the five modes at 4fffb89 in a detached checkout. The archive and reproduction matched on membership for 18,613 records. The largest non-write numerical difference was 8.38 × 10⁻¹⁰. There were 36 different residual BP write counts, discussed below. The original full-index hit counts were reproduced. A separate NumPy check agreed on 32,724 Jeffreys decisions across 27 focused assignments, with maximum absolute error 1.31 × 10⁻⁹ or less.

The follow-up includes upstream b88d7dd (PR #6). The CLI gained new modes, and the ConceptNet implementations, input hashes, budgets, random seeds and archived fixtures were unchanged. We retained the matrix. The [Section 11 native controls](benchmarks/LOGIC.md) check exact inference on authored premises. Our workloads instead ask how retrieval, native search and approximate BP behave on an exported graph. We adopt explicit eligibility, primitive evidence IDs, independent arithmetic and separate cost and exclusion records. The [uncertainty study](benchmarks/UNCERTAINTY.md) has actual trial provenance and tests parameter sharing. We lack such trials. Like the [Occupancy pilot](benchmarks/OCCUPANCY.md), we distinguish development findings from held-out evidence. No independently held-out performance estimate is claimed here.

## 2. How much does retrieval explain?

We hid 1,415 links simultaneously. Of 101,295 input rows, 99,880 remained indexed. The source-only retrieval orders first-hop links and then second-hop links by confidence and line ID. It never uses the destination to select links. The evaluator separately checks directed support before dispatch. The benchmark asks about reachable positives by construction.

| Link cap | Supported | Vanilla PLN | FG Jeffreys | FG Plugin | PeTTaChainer |
|---:|---:|---:|---:|---:|---:|
| 8 | 873 | 872 | 873 | 873 | 873 |
| 16 | 1,098 | 1,091 | 1,098 | 1,098 | 1,098 |
| 32 | 1,176 | 1,160 | 1,176 | 1,176 | 1,176 |
| 64 | 1,200 | 1,170 | 1,200 | 1,200 | 1,200 |
| 128 | 1,200 | 1,169 | 1,200 | 1,200 | 1,200 |

Counts are accepted positives out of 1,200 with original STVs, R1 and cutoff ≥ .50, without a time cutoff. At cap 8 the missing paths explain 327 of 328 native misses. The cap-128 evidence lists contain 2–95 links. A directed traversal already recovers all targets at that cap.

## 3. What explains the remaining native gap?

The earlier diagnostic comprised one full-prefix cap-8 trial and 30 cap-64 trials, covering 30 distinct pairs. **Thirty** overlap the actual cap-128 failures. The missing pair was head → linear_unit. The [failure ledger](conceptnet-review/failures.csv) identifies every pair, the independent directed witness, original evidence stamps and recovery under each configuration. Every oracle-assisted two-link replay succeeded at default limits. These replays have evaluator information and are excluded from competitive results.

| Queue | Steps | Original | Gained / lost | Reversed | Gained / lost |
|---:|---:|---:|---:|---:|---:|
| 10 | 12 | 1,169 | 0 / 0 | 1,167 | 9 / 11 |
| 10 | 96 | 1,169 | 0 / 0 | 1,167 | 9 / 11 |
| 32 | 12 | 1,014 | 4 / 159 | 1,096 | 3 / 76 |
| 32 | 96 | 1,190 | 21 / 0 | 1,191 | 23 / 1 |
| 64 | 12 | 999 | 1 / 171 | 1,103 | 5 / 71 |
| 64 | 96 | 1,190 | 21 / 0 | 1,192 | 24 / 1 |
| 128 | 12 | 999 | 1 / 171 | 1,104 | 6 / 71 |
| 128 | 96 | 1,190 | 21 / 0 | 1,192 | 24 / 1 |

All 19,200 requests used belief argument 100. Gains and losses refer to the original 10/12 ordering. With 96 steps and queue 10 all agendas drained, with no extra recovery. A larger queue can expose more competing tasks within the same selection limit. The pinned LimitSize prunes until length is strictly below its argument after an update. Trace markers counted real pruning and termination size. All 19,200 selected sequences and outputs matched ordinary calls. Each returned native proof was replayed using its own disjoint source IDs.

Fifteen targets encountered belief eviction or remained unsolved at queue 128 and 96 steps. On these targets the original order recovered 5/15 at belief limit 100 and 15/15 at both 256 and 512. With **128 tasks, 96 steps and 256 beliefs**, an exploratory full-set run recovered 1,200 with no regressions. The recovery gain was 2.58 percentage points (paired 95% interval 1.51–3.66). Twenty-one original misses responded to task and step changes alone, and the other ten responded to belief capacity. No residual failures remained. This choice was informed by the same data.

![Recovery at different task capacities](conceptnet-review/queue.png)

### Randomized insertion

Each failure and a greedily matched successful control received ten seeded permutations per configuration. Matching used closest link count without replacement and then path multiplicity. The largest neighborhoods had few successful controls. Mean sizes were 50.8 versus 37.4. The same line IDs, conditioning stamp zero, symbol map, STVs and multiset survived every shuffle. No permutation selected the headline ordering.

| Queue / steps | Failed cohort solved / 310 | Always / sometimes / never | Successful controls / 310 | Always / sometimes / never |
|---|---:|---:|---:|---:|
| 10 / 12 | 61 | 0 / 12 / 19 | 280 | 21 / 10 / 0 |
| 32 / 12 | 44 | 0 / 12 / 19 | 121 | 4 / 26 / 1 |
| 128 / 96 | 227 | 19 / 6 / 6 | 309 | 30 / 1 / 0 |

With default search, success across permutations was 71.6% for the 31 cases with ≤40 links and 38.4% for the 31 larger cases. This selected sample confounds size with initial failure. Successful proofs retained strength one and within-query confidence was stable. Up to five different stamp sets occurred. Median within-query inference time ranges were 1.02, 0.94 and 3.39 ms in table order.

## 4. What does predicate filtering change?

Literal IsA is case-sensitive. A cross-check against the parallel text export identified 810 surviving HasProperty rows collapsed into IsA. Filtering removes them **after** retrieval without refilling. With default search on 1,200 targets, 1,154 retained proofs, 14 gained proofs, 15 lost proofs and 17 had neither. Twenty lost all support, including all 15 lost successes. Twelve retained paths and remained unsolved. No successful query with surviving support became unsolved.

The class-eligible subset has 1,178 targets. It retained 1,153 successes and gained 13, reaching 1,166. Of those 13, all had task pruning before filtering and 11 had fewer removals afterward. Removing distractors changes both agenda competition and relation content. The counts over all targets fell from 1,169 to 1,168. Two property-template targets still have class paths. Sense identifiers erased by the export cannot be recovered by spelling changes.

| Population | Default before → after | Expanded before → after | Difference in changes |
|---|---:|---:|---:|
| All 1,200 | 1,169 → 1,168 | 1,200 → 1,180 | −19 |
| Class-eligible 1,178 | 1,153 → 1,166 | 1,178 → 1,178 | −13 |
| Support retained, 1,180 | 1,154 → 1,168 | 1,180 → 1,180 | −14 |
| Support lost, 20 | 15 → 0 | 20 → 0 | −5 |

Expanded search retained every supported success, gained none and lost exactly the 20 with no remaining path. The default class gain is consistent with reduced queue competition. Filtering still changes which relations the experiment asks about. It confers no measured proof advantage once expanded search already reaches the ceiling.

## 5. Which semantics match?

| Source and transformation | Engine input and rule | Requirements and assumptions | Eligibility and comparison |
|---|---|---|---|
| IsA → R1, or class-filtered IsA → filtered R1 | Native Sentence Implication, forward MP | Exported STVs and line stamps plus authored certain source | Supported operational control. Simple chain strength matches a .02 false branch |
| Same | FG Plugin or Jeffreys binary factors, synchronous BP | Add .02 false branch, true row s or .5 + c(s − .5) | Supported model outputs. Only matching single-chain parameters justify equality |
| Same | PeTTaChainer Prop, no_inverse CTV, targeted MP | Explicit false STV(.02,1), rule IDs and certain source | Supported. Comparable simple-chain strength, different confidence and proof selection |
| Class-filtered IsA → R2 | Native Inheritance, syllogistic deduction | Needs concept marginals A, B and C, absent from export | **Unsupported** for comparative scoring |
| Same | Both FG mappings compile conditional implication | Replace class inclusion with a directed binary conditional | Proxy, identical inputs to filtered R1 |
| Same | PeTTaChainer ClassEdge → Under, recursive binary composition | Authored direct and extension rules | Diagnostic, distinct class calculus |

Other source predicates never enter these adapters. Syntactic matching, property removal, the choice of relation, the added probability model and engine execution are independent decisions. The diagnostic record below preserves what actually ran.

| R2 diagnostic | Supported paths | Returned outputs | Meaning |
|---|---:|---:|---|
| Native | 1,180 | 0 | Missing metadata |
| FG Jeffreys / Plugin | 1,180 | 1,180 each | Conditional proxy |
| PeTTaChainer | 1,180 | 1,180 | Binary class composition |

For a separate authored chain with links (.8,.9) and (.7,.85), the native guard checks consistency using A, B and C. Strength is .8 × .7 + .2(C − .7B)/(1 − B), with a special branch near B = 1. Confidence is .8 × .7 × .9 × .85 = .4284. Marginal strengths (.2,.4,.5), (.3,.5,.6) and (.25,.4,.4) produced .633333, .66 and .60, respectively, with stamps [1,2]. Omitting B blocked the proof. Neither existing R2 adapter implements this formula. No assumed marginals enter the main benchmark.

## 6. What did the original STVs conceal?

Cells show **returned / accepted** positives of 1,200. S1–S3 average five settings on fixed evidence. They are repeated sensitivity measurements.

| Assignment | PLN default | PLN expanded | FG Jeffreys | FG Plugin | PeTTaChainer |
|---|---:|---:|---:|---:|---:|
| R1 S0 original | 1169 / 1169 | 1200 / 1200 | 1200 / 1200 | 1200 / 1200 | 1200 / 1200 |
| R1 S1 strength | 1070.4 / 1070 | 1200 / 1199.6 | 1200 / 1187 | 1200 / 1199.6 | 1200 / 1199.6 |
| R1 S2 confidence | 1059.4 / 1059.4 | 1199.6 / 1199.6 | 1200 / 891.8 | 1200 / 1200 | 1200 / 1200 |
| R1 S3 both | 1067.2 / 162.8 | 1199.8 / 182 | 1200 / 41.4 | 1200 / 174.4 | 1200 / 176.6 |
| filtered S0 original | 1168 / 1168 | 1180 / 1180 | 1180 / 1180 | 1180 / 1180 | 1180 / 1180 |
| filtered S1 strength | 1068.4 / 1068 | 1180 / 1179.6 | 1180 / 1167.4 | 1180 / 1179.6 | 1180 / 1179.6 |
| filtered S2 confidence | 1061 / 1061 | 1179.8 / 1179.8 | 1180 / 875.4 | 1180 / 1180 | 1180 / 1180 |
| filtered S3 both | 1067.8 / 162.4 | 1180 / 178.4 | 1180 / 41 | 1180 / 172 | 1180 / 173.6 |

[Seed ranges and outcome counts](conceptnet-review/stv.csv) separate below-cutoff answers, missing results on supported queries and retrieval misses. We froze search at 128 tasks, 96 steps and 256 beliefs before comparing perturbations. Default uses 10, 12 and 100. Both use original insertion order. We chose the larger configuration on these S0 queries, so its transfer to other workloads remains open.

On R1 across the five S3 seeds, expanded search added 663 proofs. Of these, 91 cleared .5 and 572 fell below it. Fifteen existing proofs changed stamps, strength and confidence. Five of those newly cleared .5. No accepted result was lost. Across 1,146 source clusters, the paired S3 gain was 11.05 percentage points in returned proofs (95% interval 9.62–12.59) and 1.60 in acceptance (1.26–1.98). This moves PLN from behind Plugin and PeTTaChainer to the largest mean S3 acceptance count, with overlapping seed ranges. S1 added 648 proofs and S2 added 701, all accepted. Two of 6,000 S2 trials and one S3 trial still lacked a proof. Confidence reranking on seed 0 yielded the same expanded counts as fixed order (1,200 S2 and 170 S3).

The export sets all strengths to one. Confidence affects retrieval ordering, native agenda priority, proof confidence and selection. Reranking S2 and S3 left these cap-128 mean acceptances unchanged. At fixed order the native S2 losses were missing proofs. All Jeffreys S2 losses were threshold rejections. Plugin uses raw strength for a single link, though confidence can enter revision of repeated evidence. PeTTaChainer uses confidence in backward scheduling and variance propagation. Its CTV mean uses the two conditional branches. Stable means do not establish good uncertainty estimates.

## 7. Where does the threshold matter?

For absorption → sorption → natural_process, stamps 9488 and 74102, both original confidences are .9091. Conditioning on the source gives first-step strength t and second-step strength t² + .02(1 − t). Native MP propagates confidence as the product of both input strengths and confidences at each step. PeTTaChainer independently weights the .02 branch by the complement and uses its own variance-to-confidence formula. Plugin matches these strengths on this simple path. Jeffreys sets t = .5 + c(s − .5). The controlled execution and arithmetic agreed within 10⁻⁸ for every step.

| Strength | Native, Plugin and PeTTaChainer, steps 1 → 2 | Jeffreys, steps 1 → 2 |
|---|---|---|
| .70 | .70 → .496 | .68182 → .471242 |
| .75 | .75 → .5675 | .727275 → .534383 |

The positive root of t² − .02t − .48 = 0 is about .703. At .50, .60 and .70, default PLN returned 1,075 proofs and expanded PLN and the others returned 1,200 outputs, with zero acceptances. At .75 those same counts cleared the threshold. Single-path arithmetic explains the boundary without ordering or proof choice. Search still controls which proofs exist, and multipath BP need not equal a chain calculation.

In the additional 28,800 uniform-confidence calls, strength stayed one. At c = .20 and .80, Jeffreys chain scores were .368 and .812. On the full set it accepted zero at .20, .35 and .40 and all targets at .45, .60 and .90. Plugin and PeTTaChainer accepted 1,200 throughout. Default PLN returned and accepted 1,185 throughout. Expanded PLN returned and accepted all 1,200 across those six settings. Uniform confidence changes agenda ties. The same numerical threshold does not confer the same epistemic interpretation on all scores.

The generated curves include .05 through .90 and .01 steps from .45 through .55. Positive coverage includes abstentions. Precision, recall and F1 use the separate judged challenge with its own denominator. Source-derived weights and synthetic perturbations supply neither observed frequencies nor justified confidence trial counts. These experiments do not assess calibration.

![Uniform strength and confidence, then mean S3 acceptance by threshold](conceptnet-review/sensitivity.png)

[Curve data](conceptnet-review/curves.csv). Several series coincide. The threshold panel averages the same five seeds.

## 8. Which settings offer the best observed cost?

The five-arm confirmation used one active engine at a time, the same 1,200 requests and freshly retrieved, identity-checked evidence. Every request ran to completion. Deadline counts are retrospective. The 100-query sample, spaced across evidence sizes, was repeated three times with rotated order. We report the single full pass below, keeping repetitions out of the denominator.

| Arm | Accepted | ≤5 ms | ≤100 ms | Median ms | Mean ms | P95 ms | Solve median ms | Peak RSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| PLN default | 1,169 | 1,157 | 1,169 | 2.56 | 2.74 | 4.35 | 1.01 | 17.39 |
| PLN expanded | 1,200 | 1,005 | 1,200 | 2.35 | 3.52 | 10.02 | 1.08 | 17.54 |
| FG Jeffreys | 1,200 | 365 | 1,200 | 6.33 | 8.53 | 18.90 | 3.24 | 31.4 |
| FG Plugin | 1,200 | 318 | 1,200 | 6.60 | 8.78 | 19.04 | 3.25 | 30.8 |
| PeTTaChainer | 1,200 | 0 | 1,192 | 32.88 | 35.52 | 48.95 | 13.98 | 225.9 |

[Full statistics and eight deadlines](conceptnet-review/comparison.csv) include tail percentiles, throughput, total batch wall time and proof counts where applicable. In the confirmation the mean-cost frontier consists of default and expanded PLN. Expanded PLN alone is on the median-cost frontier. It first met full recovery at the tested 50 ms cutoff. Its mean increased by .776 ms (paired 95% interval .580–.991) and solver time by .953 ms (.766–1.156). Slower tails matter even when the median falls. Three repeated passes gave respective request medians of 2.24, 2.14, 6.57, 6.29 and 34.28 ms. The full native grid is exploratory. It was timed separately, so small differences between passes should not be interpreted as optimization effects.

The original 17.55 MiB figure for both native settings was a shared worker high-water mark. [Six fresh runs](conceptnet-review/memory.csv) alternated default and expanded order across three pairs, each processing 1,200 queries. Startup took 56–59 ms. Sampling parent and forked child separately at 841–851 Hz gave maximum individual-process increases over parent startup of .15 and .27 MiB. We use the larger observed process peak, avoiding a sum of shared pages. The small difference cannot establish equal memory use or a reliable advantage.

Warm end-to-end time includes retrieval, checking ordered IDs, constructing symbols and requests from precomputed links, transport, a clean child fork from a loaded host, KB or graph construction, query, extraction, validation and reset. Dataset and sidecar loading took .319 s, split and index construction .129 s. Cold host loads were .054 s for native PLN, .103 s per graph mapping and 10.53 s for PeTTaChainer. No launch costs enter warm latency. For PeTTaChainer, mean KB construction and query cost were 14.45 ms each. Graph compilation averaged .54–.55 ms. Native agenda initialization is inside the query. Grounding and proof building are included in the public operations that perform them. The extraction clock covers post-query materialization. Transport and reset are the unallocated wall time after subtracting disjoint components. RSS sampling can miss short peaks.

The earlier 100-pair, three-rotation cap-128 subset measured lookup, compilation and solve with batched transport. Its respective default medians were .706, 2.748, 2.881 and 12.851 ms. The new per-request boundary includes additional work. The Ryzen AI 7 350 had 16 logical CPUs, 30 GiB addressable RAM, AC power and the performance governor. No unrelated benchmark throughput was scheduled during timing. This was a shared desktop.

![Measured time components](conceptnet-review/parts.png)

## 9. Does ranking distinguish senses?

The [authored challenge](tests/evaluation/ranking.py) has 12 intended positives, 12 reachable wrong senses and 12 disjoint negatives. The 12 unjudged candidates receive no labels or scores in metrics. Each source gets one common masked cap-128 neighborhood across candidates. All easy negatives lack a path and remain in coverage. No engine receives extra retrieval budget for an unavailable candidate. We found no independent labels for a defensible expansion.

| Arm | Answered / 36 | Precision | Recall | Expected MRR (95% interval) | Pessimistic–optimistic |
|---|---:|---:|---:|---:|---:|
| PLN default | 22 | .500 | .917 | .708 (.563–.813) | .500–.917 |
| PLN expanded | 24 | .500 | 1 | .750 (.750–.750) | .500–1 |
| FG Jeffreys | 24 | .500 | 1 | .854 (.771–.938) | .750–.958 |
| FG Plugin | 24 | .500 | 1 | .750 (.750–.750) | .500–1 |
| PeTTaChainer | 24 | .500 | 1 | .750 (.750–.750) | .500–1 |

We sort answered scores descending after rounding to eight decimals. Uniform tie permutations give expected reciprocal rank. Reversing candidate order leaves it unchanged. Unavailable candidates cannot outrank a scored answer. An unanswered positive earns zero even if it is the only missing candidate. Keeping all 12 source groups gives the same MRR on the full, retrieved (24) and answered (22 or 24) lists. Coverage differs. Dropping weak competitors can improve rank without better discrimination. The degenerate .750 intervals come from identical two-way ties.

| Paired expected MRR | Difference | Wins / ties / losses | 95% interval | Two-sided sign p |
|---|---:|---:|---:|---:|
| Jeffreys − PLN | .146 | 6 / 6 / 0 | .063 to .250 | .031 |
| Jeffreys − Plugin | .104 | 6 / 5 / 1 | .021 to .188 | .125 |
| Jeffreys − PeTTaChainer | .104 | 6 / 5 / 1 | .021 to .188 | .125 |
| PeTTaChainer − PLN | .042 | 1 / 10 / 1 | −.063 to .188 | 1 |

Intervals throughout resample source clusters with replacement 2,000 times, seed 1977, using 1,146 sources for recovery and latency. The exact sign tests discard ties, are exploratory and unadjusted, and none clears a four-test Bonferroni threshold. The Jeffreys advantage is descriptive. All arms accept many competing senses. For example, salmon → fish and salmon → color both survive property filtering.

Expanded PLN accepted all 12 intended and all 12 hard alternatives, with 12 abstentions, no accepted easy negatives, F1 .667 and tie-aware top-1 .500. Filtered results were 9 intended, 9 hard, 18 abstentions, precision .500, recall .750, F1 .600, expected MRR .583 (.417–.750 pessimistic to optimistic) and top-1 .417.

Expanded minus default MRR was +.042 (1 win, 10 ties, 1 loss, paired 95% interval −.063 to .188). Against Jeffreys it was −.104 (1, 5, 6, −.188 to −.021). It tied Plugin and PeTTaChainer in every group. The two-sided exact sign test against Jeffreys gave p = .125. Across four expanded contrasts in each of two representations all eight Bonferroni-adjusted p-values were 1. Bootstrap intervals are descriptive and unadjusted.

![Earlier four-arm source-level uncertainty in MRR](conceptnet-review/rank.png)

## 10. Numerical and evidentiary limits

| Original matrix accounting | Count |
|---|---:|
| Logical evaluations across 4,968 cells | 5,542,272 |
| Retrieval misses including copied conditions | 1,895,080 |
| Invoked appearances | 3,647,192 |
| Physical calls in 57,312 verified shards | 2,674,256 |
| Reuses of unchanged filtered evidence | 972,936 |
| Unsupported native R2 invocations, included above | 291,056 |
| Physical BP limits / logical appearances | 444 / 648 |
| Process failures | 0 |

The earlier 1,317,648 misses count only independently scheduled attempts. The wider denominator includes unchanged filtered cases with no support. The 204 additional limit appearances reuse identical R1 results. Independent structural replay checked every physical output against the source IDs, mapping and request. It does not prove the truth of each target.

All 444 physical limits were 150-sweep path trials with 5–16 links. Plugin accounted for 371, Jeffreys 73. There were 240 R1 and 204 proxy runs. Every limit had cycle rank one (302) or two (142). Many cyclic graphs converged. The follow-up sampled 12 records per mapping across graph sizes and cycle ranks, retaining repeated workloads and comparing decisions only diagnostically.

| Schedule | Rate | Converged / 24 | Limit | No output |
|---|---:|---:|---:|---:|
| Synchronous 150 | .8 | 0 | 24 | 0 |
| Synchronous 600 | .8 | 23 | 0 | 1 |
| Synchronous 600 | .5 | 23 | 1 | 0 |
| Synchronous 600 | 1 | 17 | 1 | 6 |
| Residual, 600 writes per edge | .8 | 24 | 0 | 0 |

### Exact decisions and approximation error

The earlier count of one crossing compared residual BP with a **last unconverged estimate**. Joining on shard and trial and comparing with the exact model answers a different question. The selected 24 records represent 19 distinct factor models, including 14 defined ones. Each row below counts a configuration separately. Convergence and error columns use only defined models, with error computed on converged outputs.

| Population at 600, rate .8 | Evaluated | Defined | Converged on defined | Wrong decisions | Undefined | MAE |
|---|---:|---:|---:|---:|---:|---:|
| Selected Jeffreys, synchronous | 12 | 12 | 12 | 0 | 0 | .13076 |
| Selected Jeffreys, residual | 12 | 12 | 12 | 0 | 0 | .13076 |
| Selected Plugin, synchronous | 12 | 6 | 6 | 2 | 6 | .14329 |
| Selected Plugin, residual | 12 | 6 | 6 | 3 | 6 | .12921 |
| Wider distinct models, synchronous | 341 | 326 | 325 | 9 | 15 | .04310 |
| Wider distinct models, residual | 341 | 326 | 326 | 10 | 15 | .04255 |

[All selected settings](conceptnet-review/selected_summary.csv) and [distinct models by mapping](conceptnet-review/by_population.csv) retain convergence and error denominators. The selected synchronous and residual MAEs were .13494 and .13025, with RMSE .18222 and .17235. The three discrepancies were Plugin R2 conditional proxies under S1. All three exact probabilities fall below .5.

| Trial | Exact | Synchronous | Residual |
|---|---:|---:|---:|
| electricity → physical_phenomenon, overlap | .456056512 | .685775988 | .685775986 |
| face → appearance, flip10 | .462945056 | .047574205 | .793844621 |
| production → presentation, overlap | .496128904 | .550762927 | .550762924 |

Each graph has two independent cycles. The electricity paths rejoin at X4 and X7, face at X5 and X6, production at X1 and X7. The source is fixed true. The binary false branch has probability .02, and true branches reach .98651 for face and .99647 for production. No binary row is deterministic in these three compiled models. Shared dependencies can distort loopy messages. Synchronous BP made the same decision as exact on face while missing the probability by .41537.

In 432 targeted runs we varied initialization, rate, budget, schedule and tolerance. For face, initial probability .2 led both schedules to the low estimate whenever they converged, and .8 to the high estimate. With uniform messages at the reference settings they split. All converged electricity and production estimates stayed on their high sides. Independent post-run L1 residuals for the six reported positive-mass estimates were below 10⁻⁹. Across the grid some synchronous final residuals reached 1.87 times the tolerance because the stopping comparison precedes the last mixed update. No converged residual-schedule grid run exceeded its tolerance on rechecking. These observations support schedule-sensitive fixed points and approximation error. They do not establish a solver defect.

### Undefined posteriors

| Plugin stress trial | Synchronous | Residual | Supported assignments | Exact Z |
|---|---:|---:|---:|---:|
| challenge → speech_act, flip10 | .510000 | .510005 | 0 | 0 |
| challenge → speech_act, flip30 | .510000 | .510005 | 0 | 0 |
| job → work, flip20 | .010000 | .010001 | 0 | 0 |
| table_tennis → fun, flip30 | .519800 | .519731 | 0 | 0 |
| head → structure, flip20 | .019404 | .019404 | 0 | 0 |
| beam → electromagnetic_radiation, flip10 | No output | .510010 | 0 | 0 |

All reported numbers in this table came from converged solvers. Four residual scores cleared .5. None has a valid model decision. The flip intervention changes unit strengths to zero. With the source certain, two paths can force the same variable true and false. In challenge, demand forces request false and questioning forces request true. Boolean support, floating weights and rational elimination confirm structural zero. Removing the flip or using a Jeffreys mapping restored positive support for all 15 distinct inconsistent models. These are stress assumptions, with no evidence that the source itself asserts a contradiction.

### Wider audit and accounting

All 444 physical limits were tractable, yielding 58 distinct models. Of these records, 246 had zero mass (14 models) and the rest had positive mass. All were already abstentions. A separate scan of 1,252 previously converged records with matching directed scopes and query yielded 274 distinct models. It found 36 invalid rejections (one model, 54 logical appearances including filtered reuse) and 42 disagreements among 1,216 defined records (six models, including one exact cutoff tie). These exclusions remove no positive acceptances. The two sets of 24 clean tree and cyclic control records contributed four and five distinct models respectively, with no decision errors. No other graphs were screened for support.

Across the 341 models, the fresh residual run gave eight false accepts and two false rejects. The latter were exact .5 ties within 5 × 10⁻¹⁰ of the threshold. Synchronous gave seven false accepts and two false rejects, including one such tie. The wider set contains the selected cases. Neither population estimates general error rates. Exact inference refers to the supplied factor product, without any claim of semantic truth.

![Converged marginals on distinct models and paired filtering changes](conceptnet-review/reliability.png)

The last round added 55,552 native calls across the fixed, focused and reranked matrix, 160 pilot calls, 7,200 fresh memory calls and 1,114 BP calls. The 57,552 native slots include 1,200 reused expanded S0 results and 800 retrieval misses. Across all BP controls there were 985 convergences, 125 limits and four missing outputs. Replays, factor compilation and tests are separate. The prior follow-up retained 94,485 calls. The archives preserve solver outcomes separately from reference validity.

For the 36 historical discrepancies (17 warm and 19 cold writes), ordered graph IDs and edits matched. Two further replays with Python hash seeds 0 and 271 reproduced all local non-timing fields. Python 3.11 and 3.14 previously agreed locally. The pinned scheduler sorts dirty factors, uses insertion serials for exact residual ties, checks a fair turn every eight writes and stops at 10⁻⁹. The affected probabilities differed by at most 8.38 × 10⁻¹⁰ with no decision changes. Platform math and near-tie ordering remain plausible but unverified. Historical per-write traces are unavailable. No tolerance was changed.

On original S0 R1 paths, the 2,016 cases yielded 1,354 native proofs, 2,014 Jeffreys answers, 1,994 Plugin answers and 1,967 PeTTaChainer proofs. Clean depth-eight single paths gave 20/30 native versus 30/30 for each other arm. The earlier live/cold comparisons found no discrepancies above 10⁻⁸ across 11,520 PeTTaChainer and 19,200 residual BP comparisons. Destructive PeTTaChainer edits rebuild the KB. These path and edit controls address different questions from full-cap recovery.

No result establishes general accuracy, calibration, semantic equivalence of R2, an out-of-sample optimum or superiority on unrelated workloads. The transferable findings concern what to measure separately — retrieval, semantic eligibility, search, convergence, acceptance and resource cost.
