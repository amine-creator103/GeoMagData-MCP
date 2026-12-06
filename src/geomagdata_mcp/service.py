import csv
import io
import json
from collections.abc import Callable
from typing import Literal

from geomagdata_mcp.errors import GeoError
from geomagdata_mcp.models import (
    AnalysisReport,
    ExportPreview,
    ObservationSeries,
    Page,
    ScalarQuery,
    SeriesPreview,
)
from geomagdata_mcp.provider import Provider
from geomagdata_mcp.science import anomalies, extract, statistics

PREVIEW_BYTES = 98_304


def page[T](
    items: list[T],
    search: str,
    offset: int,
    limit: int,
    retrieved: str,
    searchable: Callable[[T], str],
) -> Page[T]:
    keyword = search.casefold().strip()
    matched = [item for item in items if keyword in searchable(item).casefold()]
    return Page(
        items=matched[offset : offset + limit],
        count=len(matched),
        offset=offset,
        truncated=offset + limit < len(matched),
        retrieved_utc=retrieved,
    )


def preview(series: ObservationSeries, limit: int) -> SeriesPreview:
    rows = []
    budget = PREVIEW_BYTES
    for row in series.rows[:limit]:
        budget -= len(row.model_dump_json().encode()) + 1
        if budget < 0:
            break
        rows.append(row)
    return SeriesPreview(
        parameters=series.selected,
        rows=rows,
        preview_truncated=len(rows) < len(series.rows),
        quality=series.quality,
        provenance=series.provenance,
    )


def spreadsheet_cell(value: object) -> object:
    if isinstance(value, str) and value.lstrip().startswith(
        ("=", "+", "-", "@", "＝", "＋", "－", "＠")
    ):
        return "'" + value
    return value


def export(series: ObservationSeries, limit: int, format: Literal["csv", "json"]) -> ExportPreview:
    result = preview(series, limit)
    if format == "json":
        body = json.dumps(
            [row.model_dump() for row in result.rows],
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
    else:
        output = io.StringIO(newline="")
        writer = csv.writer(output)
        writer.writerow(["time", *(spreadsheet_cell(p.name) for p in result.parameters)])
        for row in result.rows:
            writer.writerow(
                [
                    row.time,
                    *(
                        json.dumps(v, ensure_ascii=False, allow_nan=False)
                        if isinstance(v, list)
                        else spreadsheet_cell(v)
                        for v in row.values
                    ),
                ]
            )
        body = output.getvalue()
    return ExportPreview(
        format=format,
        text=body,
        preview_truncated=result.preview_truncated,
        provenance=result.provenance,
        parameters=result.parameters,
    )


async def report(
    provider: Provider, query: ScalarQuery, ddof: int, threshold: float | None, preview_size: int
) -> AnalysisReport:
    series = await provider.read(query.selection())
    scalar = extract(series, query)
    return AnalysisReport(
        analysis=statistics(scalar, ddof),
        quality=series.quality,
        provenance=series.provenance,
        metadata=series.metadata,
        anomalies=anomalies(scalar, threshold, preview_size) if threshold is not None else None,
    )


def enforce_preview(value: int, limit: int) -> None:
    if value > limit:
        raise GeoError("limit", f"Preview limit is {limit}.")
