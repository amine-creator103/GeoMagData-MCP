"""Benchmark seeded synthetic series and offline MCP latency."""

import asyncio
import json
import platform
import statistics as stdlib
import tracemalloc
from datetime import UTC, datetime, timedelta
from importlib.metadata import version
from time import perf_counter_ns

import numpy as np
from mcp.shared.memory import create_connected_server_and_client_session

from geomagdata_mcp.cache import MetadataCache
from geomagdata_mcp.http import decode_json
from geomagdata_mcp.models import ParameterMetadata
from geomagdata_mcp.parsing import parse_rows
from geomagdata_mcp.quality import summarize
from geomagdata_mcp.science import ScalarSeries, anomalies, statistics
from geomagdata_mcp.server import create_server
from geomagdata_mcp.settings import Settings
from geomagdata_mcp.timeaxis import NANO, instant


def quantiles(points):
    q25, _, q75 = stdlib.quantiles(points, n=4, method="inclusive")
    return {"median_ms": round(stdlib.median(points), 5), "iqr_ms": round(q75 - q25, 5)}


def measure(operation, repeats=15):
    operation()
    times = []
    for _ in range(repeats):
        start = perf_counter_ns()
        operation()
        times.append((perf_counter_ns() - start) / 1e6)
    return quantiles(times)


def trial(count):
    rng = np.random.default_rng(4269)
    values = rng.normal(size=count)
    base = datetime(2020, 1, 1, tzinfo=UTC)
    iso = [(base + timedelta(seconds=i)).strftime("%Y-%m-%dT%H:%M:%SZ") for i in range(count)]
    raw = json.dumps({"data": [[t, x] for t, x in zip(iso, values, strict=True)]}).encode()
    p = ParameterMetadata(name="Value", type="double", units="nT")
    lo, hi = instant(iso[0]), instant((base + timedelta(seconds=count)).isoformat())
    settings = Settings()
    decoded = decode_json(raw)

    def validate():
        return parse_rows(decoded["data"], [p], lo, hi, settings)

    times, rows, counts = validate()
    series = ScalarSeries(
        values, [t.ns for t in times], iso, "nT", "Value", "x", "XYZ", NANO, "begin"
    )
    results = {
        "json_decode": measure(lambda: decode_json(raw)),
        "row_validation": measure(validate),
        "quality": measure(lambda: summarize(times, rows, [p], counts, "PT1S")),
        "statistics": measure(lambda: statistics(series, 0)),
        "anomalies": measure(lambda: anomalies(series, 3.5, 25)),
    }
    tracemalloc.start()
    retained = parse_rows(decode_json(raw)["data"], [p], lo, hi, settings)
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    assert len(retained[1]) == count
    return {"rows": count, "peak_traced_bytes": peak, **results}


async def overhead():
    cache = MetadataCache(8, 60)

    async def load():
        return 1

    await cache.get("value", load)
    times = []
    for _ in range(1000):
        start = perf_counter_ns()
        await cache.get("value", load)
        times.append((perf_counter_ns() - start) / 1e6)
    latency = []
    async with create_connected_server_and_client_session(create_server()) as client:
        await client.list_tools()
        for _ in range(25):
            start = perf_counter_ns()
            await client.call_tool("geomag_capabilities")
            latency.append((perf_counter_ns() - start) / 1e6)
    return {"cache_hit": quantiles(times), "memory_mcp_capabilities": quantiles(latency)}


if __name__ == "__main__":
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "os": platform.system(),
                "machine": platform.machine(),
                "versions": {d: version(d) for d in ("mcp", "numpy", "pydantic", "httpx", "scipy")},
                "trials": [trial(n) for n in (100, 1000, 10_000)],
                "overhead": asyncio.run(overhead()),
            },
            indent=2,
        )
    )
