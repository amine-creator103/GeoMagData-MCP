import asyncio
import math
import statistics as reference
from dataclasses import replace

import numpy as np
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from geomagdata_mcp.errors import GeoError
from geomagdata_mcp.models import ScalarQuery, SeriesQuery
from geomagdata_mcp.science import (
    ScalarSeries,
    anomalies,
    compare,
    extract,
    spectrum,
    spectrum_available,
    statistics,
)
from geomagdata_mcp.timeaxis import NANO
from tests.synthetic import QUERY, SCALAR, Synthetic, setup


def scalar(values, times=None):
    times = times if times is not None else [i * NANO for i in range(len(values))]
    return ScalarSeries(
        np.asarray(values, dtype=np.float64),
        times,
        [str(t) for t in times],
        "nT",
        "Field_Vector",
        "x",
        "XYZ",
        NANO,
        "begin",
    )


def test_statistics_golden():
    out = statistics(scalar([1, 2, 3, 4, math.nan]), 1).values
    assert out == {
        "count": 4,
        "missing_count": 1,
        "min": 1,
        "max": 4,
        "mean": 2.5,
        "median": 2.5,
        "q25": 1.75,
        "q75": 3.25,
        "mad": 1.0,
        "iqr": 1.5,
        "stddev": pytest.approx(math.sqrt(5 / 3), rel=1e-14),
    }
    assert statistics(scalar([1, 2, 3, 4]), 0).values["stddev"] == pytest.approx(math.sqrt(1.25))


@pytest.mark.parametrize(
    ("values", "ddof", "count", "sigma"),
    [
        ([], 0, 0, None),
        ([math.nan], 1, 0, None),
        ([3], 0, 1, 0),
        ([3], 1, 1, None),
        ([0, 0, 0], 1, 3, 0),
        ([-1e308, 1e308], 0, 2, 1e308),
        ([-1.7e308, 1.7e308], 1, 2, None),
        ([1e308, 1e308], 1, 2, 0),
    ],
)
def test_statistics_edges(values, ddof, count, sigma):
    result = statistics(scalar(values), ddof)
    assert result.values["count"] == count
    assert result.values["stddev"] == sigma
    assert "Infinity" not in result.model_dump_json()


@given(st.lists(st.integers(-10000, 10000) | st.none(), min_size=1, max_size=80))
@settings(max_examples=75)
def test_agreement_with_standard_library(values):
    finite = [v for v in values if v is not None]
    out = statistics(scalar(values), 0).values
    assert out["count"] + out["missing_count"] == len(values)
    if finite:
        assert out["mean"] == pytest.approx(reference.mean(finite), abs=1e-12)
        assert out["median"] == pytest.approx(reference.median(finite), abs=1e-12)
        assert out["stddev"] == pytest.approx(reference.pstdev(finite), abs=1e-10)
    else:
        assert out["median"] is None


def test_mad_golden():
    values = [-2, -1, 0, 1, 12, math.nan]
    out = anomalies(scalar(values), 3.5, 2).values
    assert out["baseline_median"] == 0
    assert out["mad"] == 1
    assert out["candidate_count"] == 1
    assert out["candidates"][0]["score"] == pytest.approx(8.093877, rel=1e-9)
    assert anomalies(scalar(values), 3.5, 0).values["preview_truncated"]
    assert anomalies(scalar([1, 1, 1, 100]), 3.5, 2).values["degenerate"]
    assert anomalies(scalar([math.nan]), 3.5, 2).values["baseline_median"] is None
    assert anomalies(scalar([1, 4]), 3.5, 2).values["candidate_count"] == 0


@given(st.integers(-1000, 1000), st.integers(1, 100))
def test_mad_translation_scaling(shift, stretch):
    values = [-7, -4, -3, 0, 4, 6, 100, 150]
    base = anomalies(scalar(values), 3.5, 8).values
    moved = anomalies(scalar([x * stretch + shift for x in values]), 3.5, 8).values
    assert base["candidate_count"] == moved["candidate_count"] == 2
    for a, b in zip(base["candidates"], moved["candidates"], strict=True):
        assert a["row"] == b["row"]
        assert a["score"] == pytest.approx(b["score"], rel=1e-12)


def test_compare_golden_and_overlap():
    left = scalar([4, 7, math.nan, 8], [0, NANO, 2 * NANO, 3 * NANO])
    right = scalar([6, 4, 10, 9], [0, NANO, 2 * NANO, 4 * NANO])
    out = compare(left, right).values
    assert out["overlap"] == 3 and out["paired"] == 2 and out["missing_pairs"] == 1
    assert out["left_unmatched"] == out["right_unmatched"] == 1
    assert out["bias"] == pytest.approx(0.5)
    assert out["mae"] == pytest.approx(2.5)
    assert out["rmse"] == pytest.approx(math.sqrt(6.5))
    assert out["correlation"] == pytest.approx(-1)
    assert compare(scalar([1, 1]), scalar([2, 4])).values["correlation"] is None
    assert compare(scalar([1]), scalar([2], [NANO])).values["bias"] is None
    assert compare(scalar([1e308, -1e308]), scalar([-1e308, 1e308])).values["rmse"] is None


@pytest.mark.parametrize(
    "change",
    [
        {"unit": "degrees"},
        {"axis": "z"},
        {"frame": None},
        {"period": 2 * NANO},
        {"timestamp_location": "center"},
        {"times": [0, 0]},
        {"times": [0, NANO // 2]},
    ],
)
def test_compare_rejects_incompatibility(change):
    series = scalar([1, 2])
    with pytest.raises(GeoError, match="Comparison requires"):
        compare(series, replace(series, **change))


def test_welch_frequency_power_and_nyquist():
    n = 256
    bin_number = 32
    signal = 3 * np.sin(2 * np.pi * bin_number * np.arange(n) / n)
    series = scalar(signal)
    if not spectrum_available():
        with pytest.raises(GeoError, match="spectrum extra"):
            spectrum(series, n, 200)
        return
    result = spectrum(series, n, 200).values
    points = result["points"]
    peak = max(points, key=lambda p: p["psd"])
    assert peak["hz"] == bin_number / n
    assert result["nyquist_hz"] == points[-1]["hz"] == 0.5
    assert result["point_count"] == n // 2 + 1
    assert math.fsum(point["psd"] for point in points) / n == pytest.approx(4.5, rel=1e-12)
    assert spectrum(series, n, 2).values["preview_truncated"]
    assert spectrum(replace(series, unit=""), n, 1).unit == "1/Hz"
    assert spectrum(replace(series, unit=None), n, 1).unit is None
    for invalid, segment in [
        (replace(series, period=None), n),
        (scalar(np.r_[signal[:-1], math.nan]), n),
        (replace(series, times=[0, *series.times[:-1]]), n),
        (series, 512),
    ]:
        with pytest.raises(GeoError, match="complete regular"):
            spectrum(invalid, segment, 1)


def test_extract_vector_fill_and_invalid_component():
    async def run():
        client, provider, _ = setup(Synthetic())
        async with client:
            series = await provider.read(SeriesQuery(**QUERY))
            y = extract(series, ScalarQuery(**(SCALAR | {"component": 1})))
            assert y.axis == "y" and y.unit == "nT"
            assert np.isnan(y.values[3]) and y.values[2] == 0.0
            with pytest.raises(GeoError, match="unique component"):
                extract(series, ScalarQuery(**(SCALAR | {"component": "bad"})))
            with pytest.raises(GeoError, match="zero-based"):
                extract(series, ScalarQuery(**(SCALAR | {"component": None})))
            string_query = QUERY | {"parameters": ["Original_Format"]}
            strings = await provider.read(SeriesQuery(**string_query))
            with pytest.raises(GeoError, match="numeric"):
                extract(strings, ScalarQuery(**SCALAR))

    asyncio.run(run())


def test_dispersion_at_large_common_baseline():
    # The exact deviations from the midpoint are -1 and +1.
    baseline = 10**16
    series = scalar([baseline, baseline + 2])
    assert statistics(series, 0).values["stddev"] == pytest.approx(1.0, rel=1e-15)
    assert statistics(series, 1).values["stddev"] == pytest.approx(math.sqrt(2), rel=1e-15)
    assert statistics(series, 0).values["mad"] == 1.0
    other = scalar([baseline, baseline + 4])
    assert compare(series, other).values["correlation"] == pytest.approx(1.0, rel=1e-15)
