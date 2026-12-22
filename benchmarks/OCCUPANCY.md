# Occupancy forecast development pilot

The pilot uses [Luis Candanedo’s UCI Occupancy Detection dataset](https://doi.org/10.24432/C5X01N), distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The transformations below apply to the pinned archive in [sources.json](sources.json). All reported scores come from development or validation blocks. No official test score or final chronological score was computed.

## Timestamp audit

The raw data alternate between 59-, 60- and 61-second steps within files. Under the [protocol](../docs/EXPERIMENTAL_SETUP.md), any step over one minute resets the filter. Requiring an exact target timestamp without crossing a break leaves **zero eligible 5- and 15-minute forecasts** on the raw clock. No later-horizon scores are available under this rule.

We retained the raw analysis and added a separate sensitivity analysis. The aligned clock advances timestamps ending in :59 by one second. All other timestamps remain unchanged. The reader rejects collisions. No readings or labels were interpolated. The two remaining gaps run from February 4 at 10:43 to 17:51 and February 10 at 09:33 to February 11 at 14:48. Neither alignment nor forecasting crosses a split. Freeze the clock convention before final scoring.

- **Official.** Keep 8,143 training rows and the two test files of 2,665 and 9,752 rows separate. This is contemporaneous classification. Select regularization on February 9–10 within the training file, then refit on that entire file. The test files stay outside fitting and selection.
- **Chronological.** Pool by timestamp, collapse exact duplicates and quarantine conflicting readings. The pinned data have neither duplicates nor conflicting timestamps. Split 17 calendar days into February 2–11 for training (11,360 rows), February 12–14 for validation (4,320), and February 15–18 for final evaluation (4,880). Each protocol fits its own models. The official file designations do not define the chronological partitions.

See [timestamps, gaps and class counts](occupancy-splits.json) and [eligible origin counts and seeds](occupancy-origins.json).

## Clean validation results

Every method returned predictions at 100% of eligible origins with a 0% missing prediction rate. Brier loss is lower for better probability forecasts. The validation labels also select logistic regularization, so this is a development comparison.

| Clock and validation block | Minutes | Origins | Prevalence | Logistic | Independent frame | HMM filter |
|---|---:|---:|---:|---:|---:|---:|
| Raw official training subset | 0 | 2,014 | .2179 | .0231 | .0269 | **.0228** |
| Raw chronological | 0 | 4,320 | .1490 | **.0100** | .0444 | .0724 |
| Aligned chronological | 0 | 4,320 | .1490 | **.0100** | .0444 | .0986 |
| Aligned chronological | 5 | 4,315 | .1491 | **.0152** | .0459 | .0918 |
| Aligned chronological | 15 | 4,305 | .1493 | **.0372** | .0561 | .0867 |

The HMM was overconfident on the aligned validation days. At horizon zero, the 1,131 forecasts in its highest bin averaged 99.69% while occupancy occurred 63.93% of the time. February 12 contributed the largest daily HMM Brier loss (.2149). February 14 had no occupied minutes. Only three validation days are available, so these results cannot establish a general ranking.

![Reliability by forecast horizon](occupancy-reliability.png)

Points show mean forecast and observed frequency in each nonempty bin. Larger markers indicate more observations. The diagonal represents perfect reliability. [Per-day and overall scores](occupancy-scores.json) include exact bin counts, class counts on common origins, Brier loss, log loss, expected calibration error and predictive variance. Days are grouped by forecast origin. Only the logarithm clips forecasts to [10⁻¹², 1−10⁻¹²]. Calibration error weights absolute gaps in ten equal-width bins by count. Predictive variance averages p(1−p) for the binary outcome. The data do not reveal posterior parameter variance.

## Baselines and sensor controls

The [fitted parameters](occupancy-models.json) include training means and standard deviations, quartile boundaries, likelihoods, transitions, coefficients and validation losses. Logistic models use L2 regularization per horizon and choose C from 0.1, 1 and 10 by minimum validation Brier loss with ties favoring smaller C. All transformations are fit on training observations. Missing logistic features take their training means.

For each sensor, the histogram model uses empirical inverse-CDF quartiles, merges ties and removes an upper edge at the maximum. Each class gets one pseudocount per bin. The two-state transition counts receive one pseudocount per cell and exclude gaps. Filtering starts at training prevalence and resets at each sequence boundary. Independent frames restore that prior for every observation. Both multiply likelihoods for available sensors only and advance the same transition matrix to the target without future observations. Python computes the pilot forecasts. Regression tests verify the filter against PeTTa on hand-calculated steps and a real validation prefix at all three horizons.

All methods see the same sensor matrix for a given condition. The aligned chronological pilot uses these developer-selected stress levels and replicate 0 of 30 seeded streams.

- **Delay.** Deliver all five sensors two minutes late. Do not carry a reading across a gap. Before delivery the filter advances prevalence without observations. After delivery it propagates for the delay plus the forecast horizon. Logistic training and tuning use the same delay.
- **Noise.** Add independent zero-mean Gaussian perturbations with standard deviation 10% of each training sensor standard deviation.
- **Missing.** Independently mask each reading with probability 20%. For this draw the independent-frame model had the lowest Brier loss at all horizons (.0607, .0614 and .0689). A single draw cannot characterize robustness.

Noise and missingness perturb validation inputs while retaining the clean fitted models. Future labels enter only training, validation selection and scoring. The final held-out runs and sensor ablations remain separate work.

## Reproduction

After fetching the pinned archive, run the following commands from the repository root using the Python 3.11 benchmark environment.

```sh
.venv/import-check/bin/python -m pip install -r benchmarks/requirements-occupancy.txt
python3 datasets.py occupancy
.venv/import-check/bin/python datasets.py occupancy-pilot
```

Both commands accept `--cache PATH` and `--output PATH`. The pilot rejects a held-out split request.
