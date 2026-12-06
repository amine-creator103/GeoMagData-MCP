import math

import pytest
from hypothesis import given
from hypothesis import strategies as st
from pydantic import ValidationError

from geomagdata_mcp.errors import GeoError
from geomagdata_mcp.models import ParameterMetadata, SeriesQuery, TimeRange
from geomagdata_mcp.parsing import metadata, normalize, parameter, parse_rows, safe_citation
from geomagdata_mcp.quality import summarize
from geomagdata_mcp.settings import Settings
from geomagdata_mcp.timeaxis import NANO, fixed_ns, instant
from tests.synthetic import DS, HI, LO, QUERY, SYNTHETIC_INFO, VECTOR, at


@pytest.mark.parametrize(
    "value",
    [
        "2020-01-01T00:00:00",
        "2020-13-01T00:00:00Z",
        "2016-12-31T23:59:60Z",
        "2020-02-30T00:00:00Z",
        "2020-01-01T00:00:00.1234567890Z",
        "2020-01-01T00:00:00-00:00",
        "0001-01-01T00:00:00+01:00",
        "2020-01-01T00:00:00+01:60",
    ],
)
def test_invalid_time(value):
    with pytest.raises(GeoError):
        instant(value)


def test_time_boundaries():
    ref = instant("2019-12-31T23:59:59.123456789Z")
    assert instant("2020-01-01T00:59:59.123456789+01:00") == ref
    assert ref.ns + 1 == instant("2019-12-31T23:59:59.123456790Z").ns
    assert instant("1969-12-31T23:59:59.999999999Z").ns == -1
    assert instant("1970-01-01T00:00:00Z").ns == 0
    assert fixed_ns("PT0.250000001S") == 250_000_001
    assert fixed_ns("P1D") == 86400 * NANO
    assert fixed_ns("P1M") is None and fixed_ns("PT0S") is None
    with pytest.raises(GeoError, match="precede"):
        TimeRange(start=HI, stop=LO).bounds()


@given(st.integers(0, 999999998), st.integers(-12, 11))
def test_time_order_and_precision(n, hour):
    local = f"2020-01-01T{12 + hour:02d}:00:00.{n:09d}{hour:+03d}:00"
    baseline = f"2020-01-01T12:00:00.{n:09d}Z"
    if hour == 0:
        local = local.replace("+00:00", "Z")
    assert instant(local) == instant(baseline)
    assert instant(f"2020-01-01T12:00:00.{n + 1:09d}Z").ns - instant(local).ns == 1


@given(st.text(max_size=15))
def test_dataset_input_validation(injection):
    malicious = f"aa/{injection}/../z"
    with pytest.raises(ValidationError):
        SeriesQuery(**(QUERY | {"dataset_id": malicious}))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (99999.0, (None, "fill")),
        (0, (0.0, None)),
        (-5, (-5.0, None)),
        ("99999.0", (None, "invalid")),
        (True, (None, "invalid")),
        (math.inf, (None, "invalid")),
        (None, (None, "null")),
        (10**309, (None, "invalid")),
    ],
)
def test_normalization(value, expected):
    assert normalize(value, parameter(VECTOR, Settings())) == expected


def test_typed_fills():
    integer = ParameterMetadata(name="K", type="integer", fill="-127")
    assert normalize(-127, integer) == (None, "fill")
    assert normalize(2**54, integer) == (None, "invalid")
    label = ParameterMetadata(name="Code", type="string", length=4, fill="NA")
    assert normalize("NA", label) == (None, "fill")
    assert normalize("     ", label) == (None, "invalid")
    assert normalize("", label) == ("", None)
    timestamp = ParameterMetadata(name="t", type="isotime", length=35)
    assert normalize("malformed", timestamp) == (None, "invalid")


@pytest.mark.parametrize(
    "change",
    [
        {"size": [2, 2]},
        {"size": [0]},
        {"size": [40]},
        {"name": "Bad/name"},
        {"units": ["nT"]},
        {"vectorComponents": ["x"]},
        {"fill": "NaN"},
        {"length": -1},
        {"type": "object"},
    ],
)
def test_bad_parameter_metadata(change):
    with pytest.raises(GeoError):
        parameter(VECTOR | change, Settings())


def test_metadata_citation_and_untrusted_text():
    meta = metadata(
        SYNTHETIC_INFO | {"x_data_info": ["first", 3]}, DS, LO, Settings(), definitive=True
    )
    assert meta.description == "Synthetic dataset for testing"
    assert meta.frame == "XYZ" and meta.data_notes == ["first"]
    assert safe_citation("https://wdcapi.bgs.ac.uk/acknowledgements/esk")
    assert safe_citation("https://user@wdcapi.bgs.ac.uk/acknowledgements/esk") is None
    assert safe_citation("https://wdcapi.bgs.ac.uk/acknowledgements/esk?token=x") is None
    assert safe_citation("https://[/") is None


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ([["2020-01-01T00:32:00Z", [0, 0, 0]]], "partial"),
        ([[LO, [0, 0]]], "partial"),
        ([[LO]], "partial"),
        ([[37, [0, 0, 0]]], "schema_drift"),
        ([["now", [0, 0, 0]]], "schema_drift"),
        ({}, "schema_drift"),
        ([], "no_data"),
    ],
)
def test_bad_rows(raw, code):
    selected = [parameter(VECTOR, Settings())]
    with pytest.raises(GeoError) as failure:
        parse_rows(raw, selected, instant(LO), instant(HI), Settings())
    assert failure.value.result.code == code


@pytest.mark.parametrize(
    ("minutes", "gaps", "missing", "duplicates", "backward"),
    [
        ([0, 2, 5], 2, 3, 0, 0),
        ([0, 1, 1], None, None, 1, 0),
        ([0, 4, 1], None, None, 0, 1),
        ([0], None, None, 0, 0),
    ],
)
def test_quality_timestamps(minutes, gaps, missing, duplicates, backward):
    selected = [parameter(VECTOR, Settings())]
    data = [[at(n), [None, "bad", 99999]] for n in minutes]
    times, rows, counts = parse_rows(data, selected, instant(LO), instant(HI), Settings())
    result = summarize(times, rows, selected, counts, "PT1M")
    assert result.cadence_gaps == gaps and result.expected_missing_timestamps == missing
    assert result.backward_steps == backward and result.duplicate_timestamps == duplicates
    assert result.usable_rows == 0 and result.missing_fraction == 1
    assert (
        result.fill_values == result.invalid_values == result.explicit_null_values == len(minutes)
    )


@given(
    st.lists(st.tuples(*([st.sampled_from([None, 0, 99999, "bad"])] * 3)), min_size=1, max_size=15)
)
def test_quality_missing_accounting(data):
    selected = [parameter(VECTOR, Settings())]
    raw = [[at(i), list(row)] for i, row in enumerate(data)]
    times, rows, counts = parse_rows(raw, selected, instant(LO), instant(HI), Settings())
    result = summarize(times, rows, selected, counts, "PT1M")
    assert result.missing_values == sum(x != 0 for row in data for x in row)
    assert result.usable_rows == sum(row == (0, 0, 0) for row in data)


def test_dimensionless_component_unit_is_distinct_from_missing():
    assert parameter(VECTOR | {"units": ["", None, "nT"]}, Settings()).units == ["", None, "nT"]
