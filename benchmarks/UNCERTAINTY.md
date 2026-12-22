# Second-order uncertainty on PeTTa

The event is two future successes. Conditional on their reliabilities, the two outcomes are independent, so the event probability is Q = θ₁θ₂. We ask how much of the distribution of Q survives when each parameter is replaced by its posterior mean.

## Main result

For independent parameters the Jeffreys point calculation recovered the exact event probability to floating-point precision. With one shared parameter it underestimated the probability by 0.01024 on average across the 90 random shared cases. The missing term is the posterior covariance.

> E[θ₁θ₂ | data] = E[θ₁ | data] E[θ₂ | data] + Cov(θ₁, θ₂ | data)

For a shared parameter the covariance is its variance. The effect is visible in balanced controls where both parameter means are 0.5. The scalar product is always 0.25.

| Observations per batch | Independent E[Q] | Independent Var(Q) | Shared E[Q] | Shared Var(Q) |
|---:|---:|---:|---:|---:|
| 2 | 0.250000 | 0.035156 | 0.291667 | 0.043837 |
| 10 | 0.250000 | 0.010851 | 0.261364 | 0.011590 |
| 100 | 0.250000 | 0.001231 | 0.251238 | 0.001241 |

Even in the independent case, the same point estimate hides very different posterior variances. Across all 270 random cases, replacing Q by its own exact posterior mean discarded 0.012870 of variance on average. Measuring this as expected squared distance from Q to a point p gives Var(Q) + (E[Q] − p)². The corresponding average loss was 0.017430 for the empirical plug-in and 0.012974 for the product of Jeffreys means. This is a squared-error measure of spread and bias, with no entropy interpretation.

## Predictive checks

| Method | MAE vs posterior mean | MAE vs latent Q | Brier | Negative log likelihood | Calibration error |
|---|---:|---:|---:|---:|---:|
| Empirical plug-in | 0.037696 | 0.077425 | 0.120699 | 1.007861 | 0.050922 |
| Jeffreys point | 0.005005 | 0.070236 | 0.119437 | 0.373145 | 0.041446 |
| Propagated | < 10⁻¹⁵ | 0.070789 | 0.119170 | 0.373924 | 0.039824 |

The propagated mean and variance agreed with the analytic reference within 2.23 × 10⁻¹⁶ and 2.43 × 10⁻¹⁷ respectively across all 279 cases. Matching the posterior mean does not guarantee the lowest realized loss on every finite sample. Jeffreys point estimates had slightly lower latent MAE and log loss. These descriptive pilot differences do not establish a performance ranking.

Only the propagated method reports parameter variance and a 95% equal-tailed credible interval for Q. These intervals covered 254 of 270 latent probabilities (94.07%), with mean width 0.32355. Coverage was 84/90 independent, 83/90 shared and 87/90 correlated. Missing uncertainty outputs from the scalar methods remain null.

Brier score and log loss compare the forecast with one held-out binary outcome per case. Only the log calculation clips probabilities to [10⁻¹², 1−10⁻¹²]. Calibration error is the count-weighted absolute difference between average prediction and event frequency in ten equal-width bins, including 1 in the last bin. The [scores](uncertainty-scores.json) include bin counts and separate posterior parameter variance from expected Bernoulli outcome noise.

## Construction and independence

- The [manifest](uncertainty-trials.jsonl) contains 30 replicates at 2, 10 and 100 observations per batch for each of three designs. Nine additional balanced controls have no simulated truth and are excluded from predictive scoring. NumPy PCG64 uses master seed 1977 and separate streams for parameters, sharing, evidence, future outcomes and posterior sampling.
- Each case has two disjoint batches. A primitive trial ID consists of its case and batch prefix and zero-based position. Repeated identical batches count once. Conflicting reuse fails. Local STV stamps 1 and 2 identify the batches. The alternative pooled view uses both stamps once. No inferred outcome is new evidence.
- Each distinct reliability starts with a Beta(½,½) prior. Independent cases draw two parameters. Shared cases draw one parameter for both batches. Correlated cases draw a hidden fair choice between those models, giving prior correlation 0.5. The posterior sharing weight comes from the pooled versus separate integrated likelihood of the observed sequences. The solver receives neither the realized choice nor the latent parameters or future labels.
- In these simulated trials the authored strength is k/n and confidence is n/(n+1). PeTTa evaluates STV.param in Plugin and Jeffreys modes. Each scalar method averages its parameter estimates over the binding hypotheses before multiplying them. Both use the same posterior sharing weight. This count convention applies only to these simulated observations.
- For propagation, Python prepares Gauss–Jacobi nodes and weights. Two nodes per independent parameter and three for a shared parameter suffice for the polynomial moments through degree four. A shared scenario binds the same value twice. PeTTa Infer.run evaluates a deterministic AND factor with posterior weights, so it does not condition on the evidence again. Python estimates interval endpoints from 32,768 separate posterior draws.
- The [reference](uncertainty-reference.json) uses rational integrated likelihoods and Beta moments, with 16,384 Monte Carlo draws per case as a check. Sixteen batches estimate sampling standard errors for the mean, variance and interval endpoints. The [PeTTa predictions](uncertainty-predictions.json) use a separate floating-point likelihood calculation and a different sampling stream. All inputs must match by manifest hash and case ID.

## Reproduction

From the repository root with the existing PeTTa prerequisites and Python 3.11, run the following commands. Skip virtual environment creation if it already exists.

```sh
python3.11 -m venv .venv/import-check
.venv/import-check/bin/python -m pip install -r benchmarks/requirements-uncertainty.txt
.venv/import-check/bin/python datasets.py uncertainty
.venv/import-check/bin/python run.py uncertainty
```

The first project command writes trials and references. The second reads the frozen benchmark inputs, runs PeTTa and writes predictions and scores. To reproduce in a separate directory use `datasets.py uncertainty --output /tmp/uncertainty` and `run.py uncertainty /tmp/uncertainty`. The latter still reads the frozen repository inputs so regenerated inputs can be compared separately.
