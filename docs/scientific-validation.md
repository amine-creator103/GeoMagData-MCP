# Scientific validation

The numerical suite uses synthetic fixtures, analytical results and an
independent standard-library reference. The live check compares JSON-based
MCP statistics to decimal arithmetic over a separate CSV response.

| Algorithm or rule | Fixture and independent expected result | Observed result and tolerance | Test |
| --- | --- | --- | --- |
| UTC normalization and ordering | Equivalent offset and UTC instants across midnight, fractional digits, adjacent nanoseconds and the Unix epoch | Exact equality; one-nanosecond difference; invalid dates, leap seconds and excess precision rejected | `test_time_boundaries`, `test_time_order_and_precision`, `test_invalid_time` |
| Vector normalization | Declared vector fill 99999, actual zero, negative observation, explicit null and invalid type | Fill/null/invalid counted separately; zero and negative preserved; malformed rows rejected; exact | `test_normalization`, `test_quality_timestamps`, `test_bad_rows` |
| Cadence and quality | Minutes [0, 2, 5] at 1 min cadence, duplicated and reversed timestamps | 2 interior gaps and 3 missing grid positions; duplicates and reversal counted; no estimate for broken grid; exact | `test_quality_timestamps`, `test_quality_missing_accounting` |
| Mean, median, linear quantiles and raw MAD | [1, 2, 3, 4, missing] gives mean 2.5, median 2.5, Q1 1.75, Q3 3.25, MAD 1 and IQR 1.5 | Exact baseline values; independent property checks against Python statistics (absolute tolerance up to 1e-10) | `test_statistics_golden`, `test_agreement_with_standard_library` |
| Population and sample standard deviation | Same finite values give square root of 1.25 at ddof 0 and square root of 5/3 at ddof 1 | Both agree; relative tolerance 1e-14 for sample standard deviation. Constant, singleton, empty and extreme values tested | `test_statistics_golden`, `test_statistics_edges` |
| Modified z-score | [-2, -1, 0, 1, 12, missing], median 0 and MAD 1 | One candidate with score 8.093877, relative tolerance 1e-9. Zero MAD suppresses scoring and reports degeneracy | `test_mad_golden`, `test_mad_translation_scaling` |
| Exact-time comparison | Paired differences [-2, 3], one missing pair and two unmatched rows | Overlap 3, paired 2, bias 0.5, MAE 2.5, RMSE √6.5 and Pearson r -1 within pytest numeric tolerance | `test_compare_golden_and_overlap`, `test_compare_rejects_incompatibility` |
| One-sided Welch PSD | 256 samples of a 3 nT peak-amplitude sine at 0.125 Hz, sampled at 1 Hz | Peak 0.125 Hz, Nyquist 0.5 Hz, 129 bins and integrated power 4.5 nT² within relative tolerance 1e-12 | `test_welch_frequency_power_and_nyquist`, full extras |
| Independent live check | Three minutes of `esk/PT1M/xyz`; compute x-component mean from WDC CSV with Decimal | See [test evidence](test-evidence.md) for the observed live comparison | `test_live_wdc` |

## Interpretation

Statistics use finite float64 observations. Mean is the sum divided by the
usable sample count. Linear quantiles interpolate at index `p × (n−1)` in
sorted order. MAD is the median of absolute deviations from the median,
without scaling. Standard deviation divides the centered squared sum by
`n−ddof`. Undefined or unrepresentable values are null. Extreme dynamic range
can incur float64 rounding or underflow.

The modified z-score is `0.67448975 × (x − median) / MAD`. A candidate
has an absolute score strictly above the requested threshold. The baseline
uses all finite observations in the query interval, including candidates.
At least three finite observations and nonzero MAD are required. High
contamination, trends, local disturbances, seasonality and instrument
changes can affect candidate scores. [NIST outlier labeling](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm)

Comparison requires matching parameter, units, labeled component, orientation,
fixed cadence and timestamp location. Both series require unique increasing
timestamps on their declared cadence grids. Metrics use exactly matched
finite pairs. Bias is the signed mean of left-minus-right differences, MAE
uses absolute differences, and RMSE uses the square root of the mean
squared differences. Pearson correlation is null for fewer than two pairs
or a constant series. Station axes remain local; agreement does not imply
that the physical vectors occupy a common global coordinate frame.

Welch uses SciPy's periodic Hann window, 50% overlap rounded down, constant
detrending, mean averaging, and one-sided density scaling. The sample rate
comes from fixed metadata cadence and exact time steps. Gaps, duplicates,
off-grid samples, unresolved fills or too few inputs reject the analysis.
A peak describes variation in the measurements. [SciPy Welch](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.welch.html)

Calibration, site changes, coordinate conventions, availability gaps and
upstream revisions limit interpretation. Header validation and provenance aid
reproducibility. Derived vector magnitudes, interpolation, calibrated
uncertainty, and forecasting are outside this release.

## Audit rerun

The initial source returned 1.1102230246251568 for both population standard
deviation and MAD of [10¹⁶, 10¹⁶ + 2]. The independent deviations from the
mathematical midpoint are exactly [-1, +1]. The remediated implementation
returned 1 for both quantities, and √2 for the sample standard deviation.
`test_dispersion_at_large_common_baseline` checks these values at relative
tolerance 1e-15. The median is still reported at target float64 precision.

The live check at 20:36:35 UTC on 2026-12-06 again returned three Eskdalemuir
samples and agreed with the independent WDC CSV Decimal mean at 0.0 nT
absolute difference. Provenance now retains the source acknowledgement URL.

An explicitly dimensionless HAPI unit remains distinct from missing unit
metadata. Welch outputs `1/Hz` for dimensionless input and null for an unknown
input unit. Synthetic tests exercise both cases.
