import asyncio
import json
import random
import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from time import monotonic
from typing import Any

import httpx

from geomagdata_mcp.errors import ErrorCode, GeoError
from geomagdata_mcp.settings import ORIGIN, Settings

ROUTES = frozenset(
    (
        "/hapi/about",
        "/hapi/capabilities",
        "/hapi/catalog",
        "/hapi/info",
        "/hapi/data",
        "/metadata/observatory-metadata",
    )
)
STATION_ROUTE = re.compile(r"/metadata/observatory-metadata/[A-Za-z0-9]{3}")
MAX_RETRY_AFTER = 900.0
TRANSIENT = frozenset((429, 500, 502, 503, 504))
REQUEST_ID = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F-]{27,36}")


def make_http(settings: Settings) -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(connect=4, read=8, write=4, pool=4),
        limits=httpx.Limits(
            max_connections=settings.connections, max_keepalive_connections=settings.connections
        ),
        follow_redirects=False,
        trust_env=False,
        headers={"User-Agent": "geomagdata-mcp/0.1.0", "Accept-Encoding": "identity"},
    )


def reject_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def reject_constant(value: str) -> None:
    raise ValueError(f"Nonstandard JSON constant: {value}")


def decode_json(raw: bytes) -> dict[str, Any]:
    try:
        obj = json.loads(
            raw.decode("utf-8"), object_pairs_hook=reject_pairs, parse_constant=reject_constant
        )
    except (ValueError, RecursionError) as exc:
        raise GeoError("schema_drift", "Malformed or ambiguous upstream JSON.") from exc
    if not isinstance(obj, dict):
        raise GeoError("schema_drift", "Expected an upstream JSON object.")
    pending: list[tuple[dict[str, Any] | list[Any], int]] = [(obj, 0)]
    while pending:
        item, depth = pending.pop()
        if depth > 20:
            raise GeoError("limit", "Upstream JSON nesting exceeds the limit.")
        if isinstance(item, (dict, list)):
            if len(item) > 20_000:
                raise GeoError("limit", "Upstream JSON collection exceeds the limit.")
            values = item.values() if isinstance(item, dict) else item
            pending.extend(
                (value, depth + 1) for value in values if isinstance(value, (dict, list))
            )
    return obj


def retry_delay(value: str | None, now: Callable[[], datetime]) -> float:
    if not value:
        return 0.0
    try:
        if re.fullmatch(r"[0-9]{1,10}", value):
            return float(value)
        target = parsedate_to_datetime(value)
        return max(0.0, (target - now()).total_seconds())
    except (ValueError, TypeError, OverflowError):
        return 0.0


class Upstream:
    def __init__(
        self,
        client: httpx.AsyncClient,
        settings: Settings,
        clock: Callable[[], float] = monotonic,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        jitter: Callable[[], float] = random.random,
    ):
        self.client = client
        self.settings = settings
        self.clock = clock
        self.now = now
        self.jitter = jitter
        self.slots = asyncio.Semaphore(settings.connections)
        self.rate_lock = asyncio.Lock()
        self.next_request = 0.0

    async def _rate(self) -> None:
        while True:
            async with self.rate_lock:
                wait = self.next_request - self.clock()
                if wait <= 0:
                    self.next_request = self.clock() + self.settings.request_spacing
                    return
            await asyncio.sleep(wait)

    async def get(self, path: str, params: Mapping[str, str]) -> tuple[int, bytes, str | None]:
        if path not in ROUTES and not STATION_ROUTE.fullmatch(path):
            raise GeoError("invalid_query", "Upstream route is outside the allowlist.")
        try:
            async with asyncio.timeout(self.settings.deadline):
                return await self._attempts(path, params)
        except TimeoutError as exc:
            raise GeoError("timeout", "The upstream deadline expired.", retryable=True) from exc

    async def _attempts(
        self, path: str, params: Mapping[str, str]
    ) -> tuple[int, bytes, str | None]:
        for attempt in range(self.settings.attempts):
            delay = 0.0
            async with self.slots:
                await self._rate()
                try:
                    async with self.client.stream(
                        "GET",
                        ORIGIN + path,
                        params=params,
                        follow_redirects=False,
                        headers={"Accept-Encoding": "identity"},
                    ) as response:
                        status = response.status_code
                        candidate = response.headers.get("x-request-id", "")
                        request_id = candidate if REQUEST_ID.fullmatch(candidate) else None
                        if 300 <= status < 400:
                            raise GeoError(
                                "upstream",
                                "Unexpected upstream redirect.",
                                http_status=status,
                                request_id=request_id,
                            )
                        last = attempt + 1 == self.settings.attempts
                        if status not in TRANSIENT:
                            body = await self._body(response)
                            if status == 200 and body:
                                expected = (
                                    "text/csv"
                                    if params.get("format") == "csv"
                                    else ("application/json")
                                )
                                actual = response.headers.get("content-type", "").partition(";")[0]
                                actual = actual.strip().lower()
                                if actual != expected:
                                    raise GeoError(
                                        "schema_drift",
                                        "Unexpected upstream media type.",
                                        http_status=status,
                                        request_id=request_id,
                                    )
                            return status, body, request_id
                        delay = retry_delay(response.headers.get("Retry-After"), self.now)
                        if status == 429 or delay:
                            async with self.rate_lock:
                                self.next_request = max(
                                    self.next_request,
                                    self.clock() + max(1.0, min(delay, MAX_RETRY_AFTER)),
                                )
                        if last or delay >= self.settings.deadline:
                            code: ErrorCode = "rate_limit" if status == 429 else "upstream"
                            raise GeoError(
                                code,
                                "Upstream temporarily unavailable.",
                                retryable=True,
                                http_status=status,
                                request_id=request_id,
                            )
                except (
                    httpx.TimeoutException,
                    httpx.NetworkError,
                    httpx.RemoteProtocolError,
                ) as exc:
                    if attempt + 1 == self.settings.attempts:
                        if isinstance(exc, httpx.TimeoutException):
                            raise GeoError(
                                "timeout", "Upstream timed out.", retryable=True
                            ) from exc
                        if isinstance(exc, httpx.RemoteProtocolError):
                            raise GeoError(
                                "partial", "Upstream response was interrupted.", retryable=True
                            ) from exc
                        raise GeoError(
                            "upstream", "Upstream connection failed.", retryable=True
                        ) from exc
                except httpx.RequestError as exc:
                    raise GeoError("upstream", "Upstream transport rejected the response.") from exc
            await asyncio.sleep(max(delay, 0.25 * 2**attempt + 0.1 * self.jitter()))
        raise RuntimeError("At least one upstream attempt is required.")

    async def _body(self, response: httpx.Response) -> bytes:
        if response.headers.get("content-encoding", "identity").lower() != "identity":
            raise GeoError("limit", "Unexpected compressed upstream response.")
        raw_length = response.headers.get("content-length", "")
        if raw_length and not re.fullmatch(r"[0-9]{1,12}", raw_length):
            raise GeoError("schema_drift", "Invalid upstream content length.")
        expected = int(raw_length) if raw_length else None
        if expected is not None and expected > self.settings.max_bytes:
            raise GeoError("limit", "Upstream response exceeds the byte limit.")
        buffer = bytearray()
        async for chunk in response.aiter_bytes(chunk_size=8192):
            if len(buffer) + len(chunk) > self.settings.max_bytes:
                raise GeoError("limit", "Upstream response exceeds the byte limit.")
            buffer.extend(chunk)
        if expected is not None and expected != len(buffer):
            raise GeoError("partial", "Upstream content length does not match the received body.")
        return bytes(buffer)
