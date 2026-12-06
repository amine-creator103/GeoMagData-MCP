import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime
from email.utils import format_datetime

import httpx
import pytest
from hypothesis import given
from hypothesis import strategies as st

from geomagdata_mcp.cache import MetadataCache, cache_key
from geomagdata_mcp.errors import GeoError
from geomagdata_mcp.http import Upstream, decode_json, retry_delay
from geomagdata_mcp.models import SeriesQuery
from geomagdata_mcp.provider import WDCProvider, check_duration, check_hapi
from geomagdata_mcp.settings import Settings
from geomagdata_mcp.timeaxis import instant
from tests.synthetic import DS, LO, QUERY, Synthetic, at, hapi, setup


class Stream(httpx.AsyncByteStream):
    def __init__(self, chunks, interrupted=False):
        self.chunks = chunks
        self.interrupted = interrupted
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            yield chunk
        if self.interrupted:
            raise httpx.RemoteProtocolError("interrupted")

    async def aclose(self):
        self.closed = True


@pytest.mark.parametrize(
    ("status", "headers", "chunks", "interrupted", "code"),
    [
        (302, {"location": "http://localhost/"}, [], False, "upstream"),
        (200, {"content-encoding": "gzip"}, [], False, "limit"),
        (200, {"content-length": "999"}, [], False, "limit"),
        (200, {"content-length": "bad"}, [], False, "schema_drift"),
        (200, {"content-length": "5"}, [b"{}"], False, "partial"),
        (200, {}, [b"x" * 80, b"y" * 81], False, "limit"),
        (200, {}, [b'{"data":'], True, "partial"),
    ],
)
def test_stream_bounded_and_closed(status, headers, chunks, interrupted, code):
    async def run():
        stream = Stream(chunks, interrupted)
        requests = []

        def fake(request):
            requests.append(request)
            return httpx.Response(status, headers=headers, stream=stream)

        async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as client:
            upstream = Upstream(client, Settings(max_bytes=160, attempts=1, request_spacing=0))
            with pytest.raises(GeoError) as err:
                await upstream.get("/hapi/catalog", {})
            assert err.value.result.code == code
            assert len(requests) == 1 and requests[0].url.host == "wdcapi.bgs.ac.uk"
            assert requests[0].headers["Accept-Encoding"] == "identity"
            assert stream.closed

    asyncio.run(run())


@pytest.mark.parametrize(
    "path", ["/hapi/../x", "https://127.0.0.1", "//localhost", "/hapi/%2f", ""]
)
def test_route_allowlist(path):
    async def run():
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(
                lambda _: pytest.fail("forbidden request"),
            )
        ) as client:
            with pytest.raises(GeoError, match="allowlist"):
                await Upstream(client, Settings()).get(path, {})

    asyncio.run(run())


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        (b"\xff", "schema_drift"),
        (b'{"x":1,"x":2}', "schema_drift"),
        (b"[]", "schema_drift"),
        (b'{"x":NaN}', "schema_drift"),
        (b'{"x":Infinity}', "schema_drift"),
        (b'{"x":' + b"[" * 24 + b"{}" + b"]" * 24 + b"}", "limit"),
        (json.dumps({"x": [0] * 20001}).encode(), "limit"),
    ],
)
def test_malformed_json(raw, code):
    with pytest.raises(GeoError) as err:
        decode_json(raw)
    assert err.value.result.code == code


@pytest.mark.parametrize(
    ("http", "app", "code"),
    [
        (200, 1201, "no_data"),
        (400, 1406, "not_found"),
        (400, 1407, "unsupported_parameter"),
        (400, 1408, "limit"),
        (400, 1405, "invalid_query"),
        (200, 1501, "upstream"),
        (401, 1200, "upstream"),
        (200, 999, "schema_drift"),
        (200, "1200", "schema_drift"),
    ],
)
def test_hapi_error_mapping(http, app, code):
    with pytest.raises(GeoError) as err:
        check_hapi(hapi(app), http, None)
    assert err.value.result.code == code and err.value.result.http_status == http
    assert err.value.result.hapi_status == (app if isinstance(app, int) else None)


def test_retry_after():
    def now():
        return datetime(2020, 1, 2, tzinfo=UTC)

    assert retry_delay("120", now) == 120
    assert retry_delay(format_datetime(datetime(2020, 1, 3, tzinfo=UTC)), now) == 86400
    assert retry_delay("invalid", now) == 0
    assert retry_delay("-3", now) == 0


def test_transient_retry_and_non_retryable_status():
    async def run():
        seen = []

        def fake(request):
            seen.append(request)
            case = request.url.params.get("test")
            if case == "auth":
                return httpx.Response(403)
            if case == "throttle":
                return httpx.Response(429, headers={"Retry-After": "100"})
            if case == "timeout":
                raise httpx.ReadTimeout("no data")
            if len(seen) == 1:
                raise httpx.ConnectError("connection failed")
            return httpx.Response(200, json={"ok": True})

        async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as client:
            settings = Settings(request_spacing=0, deadline=2)
            upstream = Upstream(client, settings, jitter=lambda: 0)
            status, body, _ = await upstream.get("/hapi/info", {})
            assert status == 200 and decode_json(body) == {"ok": True} and len(seen) == 2
            assert (await upstream.get("/hapi/info", {"test": "auth"}))[0] == 403
            assert len(seen) == 3
            with pytest.raises(GeoError) as t:
                await upstream.get("/hapi/info", {"test": "timeout"})
            assert t.value.result.code == "timeout" and len(seen) == 5
            with pytest.raises(GeoError) as e:
                await upstream.get("/hapi/info", {"test": "throttle"})
            assert e.value.result.code == "rate_limit" and len(seen) == 6
            assert e.value.result.retryable and e.value.result.http_status == 429

    asyncio.run(run())


def test_deadline_and_concurrency():
    async def run():
        seen = maximum = 0
        gate = asyncio.Event()

        async def fake(_):
            nonlocal seen, maximum
            seen += 1
            maximum = max(seen, maximum)
            if seen == 2:
                gate.set()
            try:
                await gate.wait()
                await asyncio.sleep(0.01)
            finally:
                seen -= 1
            return httpx.Response(200, json={})

        async with httpx.AsyncClient(transport=httpx.MockTransport(fake)) as client:
            short = Upstream(client, Settings(request_spacing=0, deadline=0.02))
            with pytest.raises(GeoError, match="deadline"):
                await short.get("/hapi/info", {})
            assert seen == 0
            upstream = Upstream(client, Settings(request_spacing=0, deadline=2))
            await asyncio.gather(*(upstream.get("/hapi/info", {}) for _ in range(7)))
            assert maximum == 2 and seen == 0

    asyncio.run(run())


def test_provider_cache_and_query_bounds():
    async def run():
        fake = Synthetic()
        client, provider, default = setup(fake)
        async with client:
            catalog, _ = await provider.catalog()
            assert [x.id for x in catalog] == sorted([x.id for x in catalog])
            results = await asyncio.gather(*(provider.info(DS) for _ in range(8)))
            assert results[0].parameters[1].units == ["nT", "nT", "nT"]
            assert sum(call.url.path == "/hapi/info" for call in fake.calls) == 1
            small = replace(default, max_samples=5, max_columns=3)
            limited = WDCProvider(Upstream(client, small), small)
            cases = [
                (limited, QUERY, "limit"),
                (provider, QUERY | {"parameters": ["Field_Vector"] * 2}, "invalid_query"),
                (provider, QUERY | {"parameters": ["x"]}, "unsupported_parameter"),
                (provider, QUERY | {"start": "2019-01-01T00:00:00Z"}, "invalid_query"),
                (provider, QUERY | {"stop": LO}, "invalid_query"),
                (
                    limited,
                    QUERY | {"stop": at(3), "parameters": ["Field_Vector", "Original_Format"]},
                    "limit",
                ),
            ]
            for candidate, query, expected in cases:
                with pytest.raises(GeoError) as err:
                    await candidate.read(SeriesQuery(**query))
                assert err.value.result.code == expected
            initial = await provider.read(SeriesQuery(**QUERY))
            second = await provider.read(SeriesQuery(**QUERY))
            assert initial.provenance.normalized_sha256 == second.provenance.normalized_sha256
            assert len(initial.rows) == 32
            with pytest.raises(GeoError, match="not found"):
                await provider.station("ZZZ")

    asyncio.run(run())


@pytest.mark.parametrize(
    ("start", "stop", "duration"),
    [
        ("2020-02-29T00:00:00Z", "2021-02-28T00:00:00.000000001Z", "P1Y"),
        ("2020-01-31T23:59:59Z", "2020-03-01T00:00:00Z", "P1M"),
        (LO, "2020-01-02T00:00:01Z", "P1D"),
    ],
)
def test_request_duration(start, stop, duration):
    with pytest.raises(GeoError, match="declared request duration"):
        check_duration(instant(start), instant(stop), duration)


@given(st.dictionaries(st.text(max_size=10), st.text(max_size=10), max_size=10))
def test_cache_key_canonicalization(params):
    reverse = dict(reversed(list(params.items())))
    value = cache_key("provider", "3.2", "/info", params)
    assert value == cache_key("provider", "3.2", "/info", reverse)
    assert value != cache_key("provider", "3.1", "/info", params)


def test_cache_expiry_capacity_and_cancellation():
    async def run():
        now = 0
        calls = 0
        cache = MetadataCache(1, 10, clock=lambda: now)

        async def load():
            nonlocal calls
            calls += 1
            await asyncio.sleep(0)
            return calls

        async def cancelled():
            raise asyncio.CancelledError

        assert await asyncio.gather(*(cache.get("a", load) for _ in range(8))) == [1] * 8
        now = 10
        assert await cache.get("a", load) == 2
        assert await cache.get("b", load) == 3
        assert await cache.get("a", load) == 4
        with pytest.raises(asyncio.CancelledError):
            await cache.get("c", cancelled)
        assert await cache.get("c", load) == 5

    asyncio.run(run())


def test_disallowed_station_fields_and_bad_payloads():
    from geomagdata_mcp.observatory import coordinate, station_record

    assert coordinate(True, -90, 90) is None
    assert coordinate("nan", -90, 90) is None
    assert coordinate("east", -90, 90) is None
    assert coordinate(92, -90, 90) is None
    assert coordinate(-60, -90, 90) == -60

    for body in [{}, {"attributes": {"observatory_iaga_code": "http://bad"}}]:
        with pytest.raises(GeoError):
            station_record(body, detailed=True)


@pytest.mark.parametrize("scenario", ["out_of_range_row", "changed_header", "underestimated_rows"])
def test_no_partial_analysis(scenario):
    async def run():
        fake = Synthetic()

        def handler(request):
            if request.url.path != "/hapi/data":
                return fake(request)
            payload = decode_json(fake(request).content)
            if scenario == "changed_header":
                payload["parameters"][1]["fill"] = "0.0"
            elif scenario == "out_of_range_row":
                payload["data"][0][0] = at(4)
            else:
                payload["data"] *= 2
            return httpx.Response(200, json=payload)

        settings = Settings(max_samples=3, request_spacing=0)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            provider = WDCProvider(Upstream(client, settings), settings)
            with pytest.raises(GeoError) as err:
                await provider.read(SeriesQuery(**(QUERY | {"stop": at(3)})))
            assert (
                err.value.result.code
                == {
                    "changed_header": "schema_drift",
                    "out_of_range_row": "partial",
                    "underestimated_rows": "limit",
                }[scenario]
            )

    asyncio.run(run())


def test_misleading_media_type_and_bounded_cooldown():
    async def run():
        now = 1000.0

        def handler(request):
            if request.url.path == "/hapi/info":
                return httpx.Response(200, text='{"looks":"like json"}')
            return httpx.Response(429, headers={"Retry-After": "9999999999"})

        settings = Settings(request_spacing=0, deadline=2)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            upstream = Upstream(client, settings, clock=lambda: now)
            with pytest.raises(GeoError, match="media type"):
                await upstream.get("/hapi/info", {})
            with pytest.raises(GeoError) as err:
                await upstream.get("/hapi/catalog", {})
            assert err.value.result.code == "rate_limit"
            assert upstream.next_request == now + 900

    asyncio.run(run())


@pytest.mark.parametrize(
    "argument",
    [
        {"connections": 0},
        {"attempts": True},
        {"max_bytes": 4_194_305},
        {"deadline": float("nan")},
        {"request_spacing": -1},
        {"cache_ttl": float("inf")},
    ],
)
def test_rejects_unsafe_internal_configuration(argument):
    with pytest.raises(ValueError):
        Settings(**argument)
