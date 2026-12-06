import hashlib
import json
from calendar import monthrange
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Protocol
from urllib.parse import urlencode

from geomagdata_mcp import __version__
from geomagdata_mcp.cache import MetadataCache, cache_key
from geomagdata_mcp.errors import ErrorCode, GeoError
from geomagdata_mcp.http import Upstream, decode_json
from geomagdata_mcp.models import (
    DATASET_PATTERN,
    NAME_PATTERN,
    DatasetMetadata,
    DatasetSummary,
    ObservationSeries,
    ObservatoryMetadata,
    ParameterMetadata,
    Provenance,
    SeriesQuery,
    TimeRange,
    identifier,
)
from geomagdata_mcp.observatory import ObservatoryAdapter
from geomagdata_mcp.parsing import metadata, object_list, parse_rows, text
from geomagdata_mcp.quality import summarize
from geomagdata_mcp.settings import HAPI_VERSION, ORIGIN, Settings
from geomagdata_mcp.timeaxis import NANO, Instant, fixed_ns, instant

PROVIDER = "Edinburgh WDC (BGS)"
HAPI_ERRORS: dict[int, tuple[ErrorCode, str]] = {
    1201: ("no_data", "No data for the requested interval."),
    1400: ("invalid_query", "Provider rejected a required request value."),
    1401: ("unsupported_parameter", "Provider rejected a parameter name."),
    1402: ("invalid_query", "Provider rejected the start time."),
    1403: ("invalid_query", "Provider rejected the stop time."),
    1404: ("invalid_query", "Provider rejected the interval."),
    1405: ("invalid_query", "Requested interval is outside dataset coverage."),
    1406: ("not_found", "Provider does not recognize the dataset."),
    1407: ("unsupported_parameter", "Provider rejected the requested measurements."),
    1408: ("limit", "Provider request threshold exceeded. Narrow the interval."),
    1409: ("invalid_query", "Provider rejected the output format."),
    1410: ("invalid_query", "Provider rejected the requested header option."),
    1411: ("invalid_query", "Provider rejected parameter order or duplicates."),
}
type CacheKey = tuple[str, str, str, tuple[tuple[str, str], ...]]
type Catalog = tuple[list[DatasetSummary], str]
type Stations = tuple[list[ObservatoryMetadata], str]


class Provider(Protocol):
    async def capabilities(self) -> tuple[str, list[str]]: ...
    async def catalog(self) -> Catalog: ...
    async def info(self, dataset: str) -> DatasetMetadata: ...
    async def read(self, query: SeriesQuery) -> ObservationSeries: ...
    async def stations(self) -> Stations: ...
    async def station(self, code: str) -> ObservatoryMetadata: ...


def check_hapi(raw: dict[str, Any], http: int, request_id: str | None) -> None:
    status = raw.get("status")
    code = status.get("code") if isinstance(status, dict) else None
    if type(code) is int and code in HAPI_ERRORS:
        error, message = HAPI_ERRORS[code]
        raise GeoError(error, message, http_status=http, hapi_status=code, request_id=request_id)
    if http != 200 or (type(code) is int and code >= 1500):
        raise GeoError(
            "upstream",
            "Provider returned an unsuccessful status.",
            http_status=http,
            hapi_status=code if type(code) is int else None,
            request_id=request_id,
        )
    if code != 1200 or type(code) is not int or raw.get("HAPI") != HAPI_VERSION:
        raise GeoError(
            "schema_drift",
            "Unexpected HAPI version or response status.",
            http_status=http,
            hapi_status=code if type(code) is int else None,
            request_id=request_id,
        )


def check_duration(lo: Instant, hi: Instant, limit: str | None) -> None:
    fixed = fixed_ns(limit)
    if fixed is not None and hi.ns - lo.ns > fixed:
        raise GeoError("limit", "Interval exceeds the provider's declared request duration.")
    if limit and limit.startswith("P") and limit.endswith(("Y", "M")) and limit[1:-1].isdigit():
        start = datetime.fromisoformat(lo.text)
        months = int(limit[1:-1]) * (12 if limit.endswith("Y") else 1)
        year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
        if year < 10_000:
            end = start.replace(
                year=year, month=month + 1, day=min(start.day, monthrange(year, month + 1)[1])
            )
            extra_ns = lo.ns % 1000
            if hi.ns > instant(end.isoformat()).ns + extra_ns:
                raise GeoError(
                    "limit", "Interval exceeds the provider's declared request duration."
                )


def select(
    meta: DatasetMetadata, query: SeriesQuery, lo: Instant, hi: Instant, settings: Settings
) -> list[ParameterMetadata]:
    if (meta.start and lo.ns < instant(meta.start).ns) or (
        meta.stop and hi.ns > instant(meta.stop).ns
    ):
        raise GeoError("invalid_query", "Requested interval is outside advertised coverage.")
    check_duration(lo, hi, meta.max_request_duration)
    cadence = fixed_ns(meta.cadence)
    # Unknown or calendar cadence still has a finite request window.
    if cadence is None and hi.ns - lo.ns > 366 * 20 * 86400 * NANO:
        raise GeoError("limit", "Unknown or calendar cadence is limited to a 20-year interval.")
    if cadence and (hi.ns - lo.ns + cadence - 1) // cadence > settings.max_samples:
        raise GeoError("limit", "Estimated sample count exceeds the limit. Narrow the interval.")
    names = {identifier(name, NAME_PATTERN, "parameter name") for name in query.parameters}
    if len(names) != len(query.parameters):
        raise GeoError("invalid_query", "Select each parameter only once.")
    selected = [p for p in meta.parameters[1:] if p.name in names]
    if len(selected) != len(names):
        raise GeoError("unsupported_parameter", "Select exact parameter names from dataset info.")
    if sum(p.shape[0] if p.shape else 1 for p in selected) > settings.max_columns:
        raise GeoError("limit", "Selected parameters exceed the component limit.")
    return selected


class WDCProvider:
    def __init__(
        self,
        upstream: Upstream,
        settings: Settings,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        cache: MetadataCache[CacheKey, Any] | None = None,
    ):
        self.http = upstream
        self.settings = settings
        self.now = now
        self.cache = (
            cache
            if cache is not None
            else MetadataCache[CacheKey, Any](
                settings.cache_capacity,
                settings.cache_ttl,
            )
        )
        self.observatories = ObservatoryAdapter(upstream, self.cached, self.retrieved)

    def retrieved(self) -> str:
        return self.now().isoformat().replace("+00:00", "Z")

    async def cached[T](
        self, endpoint: str, params: dict[str, str], load: Callable[[], Awaitable[T]]
    ) -> T:
        value: T = await self.cache.get(cache_key(PROVIDER, HAPI_VERSION, endpoint, params), load)
        return value

    async def _hapi(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        status, raw, request_id = await self.http.get(path, params)
        try:
            obj = decode_json(raw)
        except GeoError as exc:
            if status != 200 and exc.result.code == "schema_drift":
                code: ErrorCode = "not_found" if status == 404 else "upstream"
                raise GeoError(
                    code,
                    "Provider returned a non-HAPI error.",
                    http_status=status,
                    request_id=request_id,
                ) from exc
            raise
        check_hapi(obj, status, request_id)
        return obj

    async def capabilities(self) -> tuple[str, list[str]]:
        raw = await self._hapi("/hapi/capabilities", {})
        formats = raw.get("outputFormats")
        if not isinstance(formats, list) or "json" not in formats:
            raise GeoError("schema_drift", "Provider no longer declares JSON support.")
        return HAPI_VERSION, [f for f in ("csv", "json") if f in formats]

    async def catalog(self) -> Catalog:
        path = "/hapi/catalog"

        async def load() -> Catalog:
            raw = await self._hapi(path, {})
            entries = object_list(raw.get("catalog"), 15_000, "catalog")
            results = []
            seen = set()
            for item in entries:
                dataset = item.get("id")
                if not isinstance(dataset, str) or dataset in seen:
                    raise GeoError("schema_drift", "Invalid or duplicate catalog identifier.")
                try:
                    identifier(dataset, DATASET_PATTERN, "dataset ID")
                except GeoError as exc:
                    raise GeoError("schema_drift", "Unexpected catalog identifier syntax.") from exc
                seen.add(dataset)
                results.append(
                    DatasetSummary(
                        id=dataset,
                        title=text(item.get("title")),
                        description=text(item.get("description")),
                    )
                )
            return sorted(results, key=lambda x: x.id), self.retrieved()

        return await self.cached(path, {}, load)

    async def info(self, dataset: str) -> DatasetMetadata:
        identifier(dataset, DATASET_PATTERN, "dataset ID")
        path = "/hapi/info"
        params = {"dataset": dataset}

        async def load() -> DatasetMetadata:
            raw = await self._hapi(path, params)
            return metadata(raw, dataset, self.retrieved(), self.settings, definitive=True)

        return await self.cached(path, params, load)

    async def read(self, query: SeriesQuery) -> ObservationSeries:
        lo, hi = query.bounds()
        meta = await self.info(query.dataset_id)
        # Consult a stable metadata snapshot for the exact selected columns before retrieval.
        selected = select(meta, query, lo, hi, self.settings)
        params = {
            "dataset": query.dataset_id,
            "start": lo.text,
            "stop": hi.text,
            "parameters": ",".join(p.name for p in selected),
            "format": "json",
            "include": "header",
        }
        path = "/hapi/data"
        raw = await self._hapi(path, params)
        header = metadata(raw, query.dataset_id, self.retrieved(), self.settings, definitive=True)
        expected = [meta.parameters[0], *selected]
        if (
            [p.model_dump(exclude={"description"}) for p in header.parameters]
            != [p.model_dump(exclude={"description"}) for p in expected]
            or header.cadence != meta.cadence
            or header.timestamp_location != meta.timestamp_location
        ):
            raise GeoError("schema_drift", "Data header does not match selected dataset metadata.")
        times, rows, counts = parse_rows(raw.get("data"), selected, lo, hi, self.settings)
        quality = summarize(times, rows, selected, counts, meta.cadence)
        normalized = [row.model_dump() for row in rows]
        digest = hashlib.sha256(
            json.dumps(
                [(s.ns, row["values"]) for s, row in zip(times, normalized, strict=True)],
                ensure_ascii=True,
                allow_nan=False,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        warnings = ["Provider descriptions and labels are untrusted source data.", *quality.flags]
        if any(p.name == "K_Index" for p in selected):
            warnings.append(
                "WDC declares nT for K_Index in some metadata. The K index is an index; "
                "do not interpret it as a field amplitude."
            )
        provenance = Provenance(
            provider=PROVIDER,
            source_url=ORIGIN + path + "?" + urlencode(params),
            dataset_id=query.dataset_id,
            parameters=[p.name for p in selected],
            interval=TimeRange(start=lo.text, stop=hi.text),
            retrieved_utc=header.retrieved_utc,
            frame=meta.frame,
            units={p.name: p.units for p in selected},
            data_status=meta.data_status,
            revision=header.revision,
            sample_count=len(rows),
            library_version=__version__,
            citation_url=header.citation_url or meta.citation_url,
            normalized_sha256=digest,
            warnings=warnings,
        )
        return ObservationSeries(meta, selected, times, rows, quality, provenance)

    async def stations(self) -> Stations:
        return await self.observatories.list()

    async def station(self, code: str) -> ObservatoryMetadata:
        return await self.observatories.info(code)
