import math
from dataclasses import dataclass
from importlib.util import find_spec
from itertools import pairwise
from typing import Any

import numpy as np
from numpy.typing import NDArray
from pydantic import JsonValue

from geomagdata_mcp.errors import GeoError
from geomagdata_mcp.models import AnalysisResult, ObservationSeries, ScalarQuery
from geomagdata_mcp.timeaxis import NANO, fixed_ns

MAD_FACTOR = 0.67448975
type Array = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class ScalarSeries:
    values: Array
    times: list[int]
    labels: list[str]
    unit: str | None
    parameter: str
    axis: str | None
    frame: str | None
    period: int | None
    timestamp_location: str | None
    component_index: int | None = None


def extract(series: ObservationSeries, query: ScalarQuery) -> ScalarSeries:
    p = series.selected[0]
    if p.type not in {"integer", "double"}:
        raise GeoError("unsupported_parameter", "Analysis requires a numeric scalar component.")
    axis = None
    unit = p.units if isinstance(p.units, str) else None
    column = query.component
    if p.shape:
        if isinstance(column, str):
            if p.components is None or p.components.count(column) != 1:
                raise GeoError("invalid_query", "Choose a unique component name or index.")
            column = p.components.index(column)
        if type(column) is not int or not 0 <= column < p.shape[0]:
            raise GeoError("invalid_query", "Choose a zero-based vector component index or name.")
        if p.components and p.components.count(p.components[column]) == 1:
            axis = p.components[column]
        if isinstance(p.units, list):
            unit = p.units[column]
    elif column is not None:
        raise GeoError("invalid_query", "This parameter is already scalar.")
    if p.name == "K_Index":
        unit = None
    values: list[float] = []
    for row in series.rows:
        cell = row.values[0]
        value = cell[column] if isinstance(cell, list) and isinstance(column, int) else cell
        values.append(float(value) if isinstance(value, (int, float)) else math.nan)
    meta = series.metadata
    return ScalarSeries(
        np.array(values, dtype=np.float64),
        [x.ns for x in series.timestamps],
        [x.time for x in series.rows],
        unit,
        p.name,
        axis,
        meta.frame,
        fixed_ns(meta.cadence),
        meta.timestamp_location,
        column if isinstance(column, int) else None,
    )


def selection(series: ScalarSeries) -> dict[str, JsonValue]:
    return {
        "parameter": series.parameter,
        "component_index": series.component_index,
        "component_label": series.axis,
    }


def finite(value: float) -> float | None:
    return float(value) if math.isfinite(value) else None


def scale_for(values: Array) -> float:
    return float(np.max(np.abs(values), initial=0.0)) or 1.0


def centered(values: Array) -> tuple[Array, float]:
    # Subtract a nearby baseline before scaling. This retains small differences
    # between large representable values, while keeping mixed-sign extremes finite.
    low, high = float(np.min(values)), float(np.max(values))
    midpoint = low + (high - low) / 2 if (low >= 0 or high <= 0) else low / 2 + high / 2
    offsets = values - midpoint
    scale = scale_for(offsets)
    return offsets / scale, scale


def robust_offsets(values: Array) -> tuple[Array, float, float]:
    middle = len(values) // 2
    anchor = float(np.partition(values, middle)[middle])
    with np.errstate(over="ignore"):
        offsets = values - anchor
    if not np.all(np.isfinite(offsets)):
        scale = scale_for(values)
        return values / scale, scale, 0.0
    scale = scale_for(offsets)
    return offsets / scale, scale, anchor


def statistics(series: ScalarSeries, ddof: int) -> AnalysisResult:
    values = series.values[np.isfinite(series.values)]
    n = len(values)
    result: dict[str, Any] = dict.fromkeys(
        ["mean", "median", "min", "max", "q25", "q75", "stddev", "mad", "iqr"],
    )
    result.update(count=n, missing_count=len(series.values) - n)
    if n:
        scaled, scale, anchor = robust_offsets(values)
        q25, median, q75 = map(float, np.quantile(scaled, [0.25, 0.5, 0.75], method="linear"))
        try:
            mean = math.fsum(values) / n
        except OverflowError:
            mean_scale = scale_for(values)
            mean = (math.fsum(values / mean_scale) / n) * mean_scale
        result.update(
            mean=finite(mean),
            median=finite(anchor + median * scale),
            min=float(min(values)),
            max=float(max(values)),
            q25=finite(anchor + q25 * scale),
            q75=finite(anchor + q75 * scale),
            mad=finite(float(np.median(np.abs(scaled - median))) * scale),
            iqr=finite((q75 - q25) * scale),
        )
        if n > ddof:
            offsets, spread_scale = centered(values)
            result["stddev"] = finite(float(np.std(offsets, ddof=ddof)) * spread_scale)
    return AnalysisResult(
        method="descriptive_statistics",
        unit=series.unit,
        values=result,
        settings={
            **selection(series),
            "ddof": ddof,
            "quantile_method": "linear",
            "mad_scaled": False,
        },
    )


def anomalies(series: ScalarSeries, threshold: float, preview: int) -> AnalysisResult:
    indices = np.flatnonzero(np.isfinite(series.values))
    values = series.values[indices]
    baseline = mad = None
    count = 0
    flags: list[JsonValue] = []
    degenerate = True
    if len(values):
        scaled, scale, anchor = robust_offsets(values)
        median = float(np.median(scaled))
        deviations = scaled - median
        scaled_mad = float(np.median(np.abs(deviations)))
        baseline, mad = finite(anchor + median * scale), finite(scaled_mad * scale)
        degenerate = scaled_mad == 0.0 or len(values) < 3
        if not degenerate:
            candidate = np.abs(deviations) > (threshold / MAD_FACTOR) * scaled_mad
            positions = np.flatnonzero(candidate)
            count = len(positions)
            for position in positions[:preview]:
                i = int(indices[position])
                flags.append(
                    {
                        "time": series.labels[i],
                        "row": i,
                        "score": finite((MAD_FACTOR * float(deviations[position])) / scaled_mad),
                    }
                )
    return AnalysisResult(
        method="modified_z_score",
        unit=series.unit,
        values={
            "baseline_median": baseline,
            "mad": mad,
            "baseline_count": len(values),
            "missing_count": len(series.values) - len(values),
            "degenerate": degenerate,
            "candidate_count": count,
            "candidates": flags,
            "preview_truncated": count > preview,
        },
        settings={
            **selection(series),
            "threshold": threshold,
            "factor": MAD_FACTOR,
            "interpretation": "Candidates for review; no physical diagnosis.",
        },
    )


def compare_compatibility(left: ScalarSeries, right: ScalarSeries) -> None:
    if (
        not left.frame
        or not left.axis
        or not left.unit
        or left.period is None
        or not left.timestamp_location
        or (left.frame, left.axis, left.unit, left.period, left.timestamp_location, left.parameter)
        != (
            right.frame,
            right.axis,
            right.unit,
            right.period,
            right.timestamp_location,
            right.parameter,
        )
    ):
        raise GeoError(
            "incompatible",
            "Comparison requires matching declared units, axis, "
            "orientation, fixed cadence and timestamp location.",
        )
    for series in (left, right):
        period = series.period
        if period is None or any(b <= a or (b - a) % period for a, b in pairwise(series.times)):
            raise GeoError(
                "incompatible",
                "Comparison requires ordered unique timestamps on the declared cadence grid.",
            )


def compare(left: ScalarSeries, right: ScalarSeries) -> AnalysisResult:
    compare_compatibility(left, right)
    a = dict(zip(left.times, left.values, strict=True))
    b = dict(zip(right.times, right.values, strict=True))
    overlap = sorted(a.keys() & b.keys())
    paired = [(a[t], b[t]) for t in overlap if math.isfinite(a[t]) and math.isfinite(b[t])]
    result: dict[str, Any] = dict.fromkeys(["bias", "mae", "rmse", "correlation"])
    if paired:
        x, y = np.asarray(paired, dtype=np.float64).T
        # Subtract first when safe, retaining small differences on a large common baseline.
        with np.errstate(over="ignore"):
            raw_delta = x - y
        if np.all(np.isfinite(raw_delta)):
            scale = scale_for(raw_delta)
            delta = raw_delta / scale
        else:
            scale = max(scale_for(x), scale_for(y))
            delta = x / scale - y / scale
        result.update(
            bias=finite((math.fsum(delta) / len(delta)) * scale),
            mae=finite(float(np.mean(np.abs(delta))) * scale),
            rmse=finite(float(np.sqrt(np.mean(delta * delta))) * scale),
        )
        if len(x) >= 2:
            x_offsets, _ = centered(x)
            y_offsets, _ = centered(y)
            if np.ptp(x_offsets) and np.ptp(y_offsets):
                result["correlation"] = finite(float(np.corrcoef(x_offsets, y_offsets)[0, 1]))
    return AnalysisResult(
        method="exact_timestamp_intersection",
        unit=left.unit,
        values={
            **result,
            "overlap": len(overlap),
            "paired": len(paired),
            "missing_pairs": len(overlap) - len(paired),
            "left_unmatched": len(a) - len(overlap),
            "right_unmatched": len(b) - len(overlap),
            "all_retrieved_samples_paired": len(paired) == len(a) == len(b),
        },
        settings={
            "bias_direction": "left_minus_right",
            "axis": left.axis,
            "left_selection": selection(left),
            "right_selection": selection(right),
            "orientation": left.frame,
            "coordinates": "local observatory components",
        },
    )


def spectrum_available() -> bool:
    return find_spec("scipy") is not None


def spectrum(series: ScalarSeries, nperseg: int, preview: int) -> AnalysisResult:
    if not spectrum_available():
        raise GeoError("unavailable", "Install the spectrum extra.")
    if (
        series.period is None
        or nperseg < 16
        or nperseg > len(series.values)
        or any(b - a != series.period for a, b in pairwise(series.times))
        or not np.all(np.isfinite(series.values))
    ):
        raise GeoError(
            "incompatible",
            "Welch PSD requires a complete regular scalar grid "
            "with at least nperseg observations and nperseg >= 16.",
        )
    from scipy.signal import welch  # type: ignore[import-untyped]

    fs = NANO / series.period
    offsets, scale = centered(series.values)
    frequency, density = welch(
        offsets,
        fs=fs,
        window="hann",
        nperseg=nperseg,
        noverlap=nperseg // 2,
        detrend="constant",
        scaling="density",
        return_onesided=True,
        average="mean",
    )
    with np.errstate(over="ignore", under="ignore"):
        powers = (density * scale) * scale
    points: list[JsonValue] = [
        {"hz": float(f), "psd": finite(float(p))}
        for f, p in zip(frequency[:preview], powers[:preview], strict=True)
    ]
    density_unit = None
    if series.unit is not None:
        density_unit = f"({series.unit})²/Hz" if series.unit else "1/Hz"
    return AnalysisResult(
        method="welch_psd",
        unit=density_unit,
        values={
            "points": points,
            "point_count": len(frequency),
            "nyquist_hz": fs / 2,
            "preview_truncated": len(frequency) > preview,
            "unrepresentable_bins": int(np.sum(~np.isfinite(powers))),
        },
        settings={
            **selection(series),
            "sample_rate_hz": fs,
            "window": "periodic_hann",
            "nperseg": nperseg,
            "noverlap": nperseg // 2,
            "detrend": "constant",
            "scaling": "density",
            "one_sided": True,
            "average": "mean",
        },
    )
