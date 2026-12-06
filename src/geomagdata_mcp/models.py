import re
from dataclasses import dataclass
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

from geomagdata_mcp.errors import ErrorResult, GeoError
from geomagdata_mcp.timeaxis import Instant, instant

DATASET_PATTERN = r"^[A-Za-z0-9_-]{1,32}/[A-Za-z0-9_-]{1,24}/[A-Za-z0-9_-]{1,32}$"
NAME_PATTERN = r"^[A-Za-z0-9_][A-Za-z0-9_. -]{0,63}$"
STATION_PATTERN = r"^[A-Za-z0-9]{3}$"
DatasetId = Annotated[str, StringConstraints(pattern=DATASET_PATTERN, max_length=90)]
ParameterName = Annotated[str, StringConstraints(pattern=NAME_PATTERN, max_length=64)]
StationId = Annotated[str, StringConstraints(pattern=STATION_PATTERN, max_length=3)]
Timestamp = Annotated[str, StringConstraints(max_length=35)]
Preview = Annotated[int, Field(ge=0, le=200)]
Offset = Annotated[int, Field(ge=0, le=100_000)]
PageSize = Annotated[int, Field(ge=1, le=100)]
Search = Annotated[str, StringConstraints(max_length=80)]
Scalar = float | int | str | None
Value = Scalar | list[Scalar]


def identifier(value: str, pattern: str, label: str) -> str:
    if not re.fullmatch(pattern, value):
        raise GeoError("invalid_query", f"Invalid {label}.")
    return value


class TimeRange(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    start: Timestamp
    stop: Timestamp

    def bounds(self) -> tuple[Instant, Instant]:
        lo, hi = instant(self.start), instant(self.stop)
        if lo.ns >= hi.ns:
            raise GeoError("invalid_query", "Start must precede the exclusive stop.")
        return lo, hi


class SeriesQuery(TimeRange):
    dataset_id: DatasetId
    parameters: list[ParameterName] = Field(min_length=1, max_length=8)


class ScalarQuery(TimeRange):
    dataset_id: DatasetId
    parameter: ParameterName
    component: ParameterName | Annotated[int, Field(strict=True, ge=0, le=31)] | None = None

    def selection(self) -> SeriesQuery:
        return SeriesQuery(
            dataset_id=self.dataset_id,
            start=self.start,
            stop=self.stop,
            parameters=[self.parameter],
        )


class DatasetSummary(BaseModel):
    id: str
    title: str | None = None
    description: str | None = None


ParameterType = Literal["isotime", "integer", "double", "string"]


class ParameterMetadata(BaseModel):
    name: str
    type: ParameterType
    units: str | list[str | None] | None = None
    fill: str | int | float | None = None
    shape: list[int] = Field(default_factory=list)
    components: list[str] | None = None
    length: int | None = None
    description: str | None = None


class DatasetMetadata(BaseModel):
    dataset_id: str
    start: str | None = None
    stop: str | None = None
    cadence: str | None = None
    timestamp_location: str | None = None
    max_request_duration: str | None = None
    description: str | None = None
    citation_url: str | None = None
    frame: str | None = None
    data_status: str | None = None
    revision: str | None = None
    data_notes: list[str] = Field(default_factory=list)
    parameters: list[ParameterMetadata]
    retrieved_utc: str


class Location(BaseModel):
    latitude: float | None = None
    longitude: float | None = None
    elevation: float | None = None
    elevation_unit: str | None = None
    elevation_datum: str | None = None
    geodetic_datum: str | None = None
    valid_from: str | None = None
    valid_to: str | None = None


class ObservatoryMetadata(BaseModel):
    code: str
    name: str | None = None
    acknowledgement: str | None = None
    geographic_locations: list[Location] = Field(default_factory=list)
    geomagnetic_coordinates: None = None


class QualitySummary(BaseModel):
    samples: int
    usable_rows: int
    duplicate_timestamps: int
    backward_steps: int
    missing_values: int
    explicit_null_values: int
    fill_values: int
    invalid_values: int
    total_values: int
    missing_fraction: float | None
    cadence_gaps: int | None
    expected_missing_timestamps: int | None
    flags: list[str]


class Provenance(BaseModel):
    provider: str
    source_url: str
    dataset_id: str
    parameters: list[str]
    interval: TimeRange
    retrieved_utc: str
    frame: str | None
    units: dict[str, str | list[str | None] | None]
    data_status: str | None
    revision: str | None
    sample_count: int
    library_version: str
    citation_url: str | None = None
    normalized_sha256: str
    warnings: list[str]


class ObservationRow(BaseModel):
    time: str
    values: list[Value]


@dataclass(frozen=True, slots=True)
class ObservationSeries:
    metadata: DatasetMetadata
    selected: list[ParameterMetadata]
    timestamps: list[Instant]
    rows: list[ObservationRow]
    quality: QualitySummary
    provenance: Provenance


class AnalysisResult(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    method: str
    unit: str | None
    values: dict[str, JsonValue]
    settings: dict[str, JsonValue] = Field(default_factory=dict)


class Result[T](BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    data: T | None = None
    error: ErrorResult | None = None


class Page[T](BaseModel):
    items: list[T]
    count: int
    offset: int
    truncated: bool
    retrieved_utc: str


class SeriesPreview(BaseModel):
    parameters: list[ParameterMetadata]
    rows: list[ObservationRow]
    preview_truncated: bool
    retrieval_complete: bool = True
    quality: QualitySummary
    provenance: Provenance


class AnalysisReport(BaseModel):
    analysis: AnalysisResult
    quality: QualitySummary
    provenance: Provenance
    metadata: DatasetMetadata | None = None
    anomalies: AnalysisResult | None = None
    compared_quality: QualitySummary | None = None
    compared_provenance: Provenance | None = None


class ExportPreview(BaseModel):
    format: Literal["csv", "json"]
    text: str
    preview_truncated: bool
    provenance: Provenance
    parameters: list[ParameterMetadata]
