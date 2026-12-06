import math
import re
import unicodedata
from collections.abc import Mapping
from typing import Any, cast
from urllib.parse import urlsplit

from pydantic import ValidationError

from geomagdata_mcp.errors import GeoError
from geomagdata_mcp.models import (
    NAME_PATTERN,
    DatasetMetadata,
    ObservationRow,
    ParameterMetadata,
    ParameterType,
    Scalar,
    Value,
)
from geomagdata_mcp.settings import ORIGIN, Settings
from geomagdata_mcp.timeaxis import Instant, instant

TAG = re.compile(r"<[^<>]{0,256}>")
TYPES = {"isotime", "integer", "double", "string"}


def text(value: object, limit: int = 320) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = TAG.sub("", value[: limit * 2])
    return (
        " ".join("".join(c if unicodedata.category(c)[0] != "C" else " " for c in cleaned).split())[
            :limit
        ]
        or None
    )


def object_list(value: object, size: int, label: str) -> list[dict[str, Any]]:
    if (
        not isinstance(value, list)
        or len(value) > size
        or any(not isinstance(item, dict) for item in value)
    ):
        raise GeoError("schema_drift", f"Invalid upstream {label} collection.")
    return value


def parameter(raw: Mapping[str, Any], settings: Settings) -> ParameterMetadata:
    name, kind = raw.get("name"), raw.get("type")
    if (
        not isinstance(name, str)
        or not re.fullmatch(NAME_PATTERN, name)
        or not isinstance(kind, str)
        or kind not in TYPES
    ):
        raise GeoError("schema_drift", "Invalid parameter name or type.")
    shape = raw.get("size", [])
    if (
        not isinstance(shape, list)
        or len(shape) > 1
        or any(type(n) is not int or n < 1 or n > settings.max_columns for n in shape)
    ):
        raise GeoError("unsupported_parameter", "Unsupported vector shape.")
    components = raw.get("vectorComponents") if shape else None
    if components is not None:
        if (
            not isinstance(components, list)
            or len(components) != shape[0]
            or any(not isinstance(c, str) or not re.fullmatch(NAME_PATTERN, c) for c in components)
        ):
            raise GeoError("schema_drift", "Invalid vector component metadata.")
    units = raw.get("units")
    if isinstance(units, list):
        if (
            not shape
            or len(units) != shape[0]
            or any(unit is not None and not isinstance(unit, str) for unit in units)
        ):
            raise GeoError("schema_drift", "Invalid per-component units.")
        units = ["" if unit == "" else text(unit, 40) for unit in units]
    elif units is None or isinstance(units, str):
        # Preserve the empty HAPI unit (explicit dimensionless declaration).
        units = "" if units == "" else text(units, 40)
    else:
        raise GeoError("schema_drift", "Invalid parameter units.")
    fill = raw.get("fill")
    if fill is not None:
        if kind in {"double", "integer"}:
            if (
                type(fill) not in (str, int, float)
                or len(str(fill)) > 80
                or numeric_fill(fill, kind) is None
            ):
                raise GeoError("schema_drift", "Invalid numeric fill declaration.")
        elif not isinstance(fill, str) or len(fill) > 256:
            raise GeoError("schema_drift", "Invalid text fill declaration.")
    length = raw.get("length")
    if length is not None and (type(length) is not int or not 1 <= length <= 4096):
        raise GeoError("schema_drift", "Invalid parameter length.")
    try:
        return ParameterMetadata(
            name=name,
            type=cast(ParameterType, kind),
            units=units,
            fill=fill,
            shape=shape,
            components=components,
            length=length,
            description=text(raw.get("description")),
        )
    except ValidationError as exc:
        raise GeoError("schema_drift", "Invalid parameter metadata.") from exc


def numeric_fill(value: str | int | float, kind: str) -> int | float | None:
    try:
        if kind == "integer":
            return int(str(value))
        result = float(value)
        return result if math.isfinite(result) else None
    except (ValueError, OverflowError):
        return None


def source_stamp(value: object) -> Instant:
    if not isinstance(value, str):
        raise GeoError("schema_drift", "Expected an upstream UTC timestamp.")
    try:
        return instant(value)
    except GeoError as exc:
        raise GeoError("schema_drift", "Unsupported or malformed upstream timestamp.") from exc


def safe_citation(value: object) -> str | None:
    if not isinstance(value, str) or len(value) > 160:
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if (
        parts.scheme == "https"
        and parts.netloc == urlsplit(ORIGIN).netloc
        and re.fullmatch(r"/acknowledgements/[A-Za-z0-9]{3}", parts.path)
        and not parts.query
        and not parts.fragment
    ):
        return ORIGIN + parts.path
    return None


def metadata(
    raw: dict[str, Any], dataset: str, retrieved: str, settings: Settings, *, definitive: bool
) -> DatasetMetadata:
    definitions = object_list(raw.get("parameters"), 32, "parameter")
    parameters = [parameter(item, settings) for item in definitions]
    if (
        not parameters
        or parameters[0].type != "isotime"
        or parameters[0].shape
        or len({p.name for p in parameters}) != len(parameters)
    ):
        raise GeoError("schema_drift", "Expected unique parameters led by scalar time.")
    start = source_stamp(raw["startDate"]) if raw.get("startDate") is not None else None
    stop = source_stamp(raw["stopDate"]) if raw.get("stopDate") is not None else None
    if start and stop and start.ns >= stop.ns:
        raise GeoError("schema_drift", "Upstream coverage bounds are reversed.")
    orientation = dataset.rsplit("/", 1)[-1]
    notes = raw.get("x_data_info")
    return DatasetMetadata(
        dataset_id=dataset,
        start=start.text if start else None,
        stop=stop.text if stop else None,
        cadence=text(raw.get("cadence"), 40),
        timestamp_location=text(raw.get("timeStampLocation"), 20),
        max_request_duration=text(raw.get("maxRequestDuration"), 40),
        description=text(raw.get("description")),
        citation_url=safe_citation(raw.get("citation")),
        frame=orientation.upper() if orientation in {"xyz", "hdz"} and definitive else None,
        data_status="definitive" if definitive else None,
        revision=text(raw.get("modificationDate"), 40),
        retrieved_utc=retrieved,
        data_notes=[clean for item in notes[:10] if (clean := text(item))]
        if isinstance(notes, list)
        else [],
        parameters=parameters,
    )


def normalize(value: object, p: ParameterMetadata) -> tuple[Scalar, str | None]:
    if value is None:
        return None, "null"
    if p.type == "integer":
        if type(value) is not int or abs(value) >= 2**53:
            return None, "invalid"
    elif p.type == "double":
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or (isinstance(value, int) and value.bit_length() > 1024)
            or abs(value) > 1.7976931348623157e308
            or (isinstance(value, float) and not math.isfinite(value))
        ):
            return None, "invalid"
        value = float(value)
    elif not isinstance(value, str) or len(value) > min(p.length or 128, 128):
        return None, "invalid"
    fill = p.fill
    if fill is not None and p.type in {"integer", "double"}:
        fill = numeric_fill(fill, p.type)
    if fill is not None and value == fill:
        return None, "fill"
    if isinstance(value, str):
        if p.type == "isotime":
            try:
                value = instant(value).text
            except GeoError:
                return None, "invalid"
        else:
            # Preserve an actual empty string. Strip display control characters and markup.
            value = text(value, 128) or ""
    return value, None


def parse_rows(
    raw: object, selected: list[ParameterMetadata], lo: Instant, hi: Instant, settings: Settings
) -> tuple[list[Instant], list[ObservationRow], dict[str, int]]:
    if not isinstance(raw, list):
        raise GeoError("schema_drift", "Missing HAPI data array.")
    if len(raw) > settings.max_samples:
        raise GeoError("limit", "Retrieved too many samples. Narrow the interval.")
    if not raw:
        raise GeoError("no_data", "No samples were returned.")
    times: list[Instant] = []
    rows: list[ObservationRow] = []
    counts = {"null": 0, "invalid": 0, "fill": 0}
    for row in raw:
        if not isinstance(row, list) or len(row) != len(selected) + 1:
            raise GeoError("partial", "HAPI row width does not match the response header.")
        stamp = source_stamp(row[0])
        if not lo.ns <= stamp.ns < hi.ns:
            raise GeoError(
                "partial", "Provider returned a timestamp outside the requested interval."
            )
        values: list[Value] = []
        for p, cell in zip(selected, row[1:], strict=True):
            width = p.shape[0] if p.shape else 1
            if p.shape and cell is not None and (not isinstance(cell, list) or len(cell) != width):
                raise GeoError("partial", "HAPI vector width does not match metadata.")
            cells = (cell if cell is not None else [None] * width) if p.shape else [cell]
            normalized: list[Scalar] = []
            for element in cells:
                value, issue = normalize(element, p)
                normalized.append(value)
                if issue:
                    counts[issue] += 1
            values.append(normalized if p.shape else normalized[0])
        times.append(stamp)
        rows.append(ObservationRow(time=stamp.text, values=values))
    return times, rows, counts
