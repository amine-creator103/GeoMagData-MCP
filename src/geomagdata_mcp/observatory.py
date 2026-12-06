import math
import re
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from geomagdata_mcp.errors import GeoError
from geomagdata_mcp.http import Upstream, decode_json
from geomagdata_mcp.models import STATION_PATTERN, Location, ObservatoryMetadata, identifier
from geomagdata_mcp.parsing import object_list, text

PATH = "/metadata/observatory-metadata"


class Cached(Protocol):
    async def __call__[T](
        self, endpoint: str, params: dict[str, str], load: Callable[[], Awaitable[T]]
    ) -> T: ...


def coordinate(value: object, lo: float, hi: float) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and lo <= number <= hi else None


def station_record(raw: dict[str, Any], *, detailed: bool) -> ObservatoryMetadata:
    attributes = raw.get("attributes")
    if not isinstance(attributes, dict):
        raise GeoError("schema_drift", "Missing observatory attributes.")
    code = attributes.get("observatory_iaga_code", raw.get("observatory_iaga_code"))
    if not isinstance(code, str) or not re.fullmatch(STATION_PATTERN, code):
        raise GeoError("schema_drift", "Invalid observatory IAGA code.")
    locations = []
    if detailed:
        for entry in object_list(raw.get("locations", []), 128, "observatory location"):
            locations.append(
                Location(
                    latitude=coordinate(entry.get("latitude"), -90, 90),
                    longitude=coordinate(entry.get("longitude"), -180, 360),
                    elevation=coordinate(entry.get("elevation"), -1000, 10000),
                    elevation_unit=None,
                    elevation_datum=text(entry.get("elevation_datum"), 80),
                    geodetic_datum=text(entry.get("geodetic_datum"), 80),
                    valid_from=text(entry.get("valid_from"), 40),
                    valid_to=text(entry.get("valid_to"), 40),
                )
            )
    return ObservatoryMetadata(
        code=code.upper(),
        name=text(attributes.get("name")),
        acknowledgement=text(attributes.get("acknowledgement")),
        geographic_locations=locations,
    )


class ObservatoryAdapter:
    def __init__(self, upstream: Upstream, cached: Cached, retrieved: Callable[[], str]):
        self.http = upstream
        self.cached = cached
        self.retrieved = retrieved

    async def _get(self, path: str, params: dict[str, str]) -> dict[str, Any]:
        status, raw, rid = await self.http.get(path, params)
        if status == 404:
            raise GeoError(
                "not_found", "Observatory code was not found.", http_status=status, request_id=rid
            )
        if status != 200:
            raise GeoError(
                "upstream",
                "Observatory metadata request failed.",
                http_status=status,
                request_id=rid,
            )
        return decode_json(raw)

    async def list(self) -> tuple[list[ObservatoryMetadata], str]:
        params = {"historical_instruments": "false"}

        async def load() -> tuple[list[ObservatoryMetadata], str]:
            raw = await self._get(PATH, params)
            records = [
                station_record(item, detailed=False)
                for item in object_list(raw.get("data"), 5000, "observatory")
            ]
            if len({item.code for item in records}) != len(records):
                raise GeoError("schema_drift", "Duplicate observatory code.")
            return sorted(records, key=lambda item: item.code), self.retrieved()

        return await self.cached(PATH, params, load)

    async def info(self, code: str) -> ObservatoryMetadata:
        code = identifier(code, STATION_PATTERN, "observatory code").upper()
        path = PATH + "/" + code
        params = {"historical": "false"}

        async def load() -> ObservatoryMetadata:
            raw = await self._get(path, params)
            result = station_record(raw, detailed=True)
            if result.code != code:
                raise GeoError("schema_drift", "Provider returned a different observatory.")
            return result

        return await self.cached(path, params, load)
