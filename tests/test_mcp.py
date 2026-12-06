import asyncio
import csv
import json
import sys
from datetime import timedelta
from decimal import Decimal
from importlib.util import find_spec

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import McpError
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import AnyUrl

from geomagdata_mcp.http import Upstream, make_http
from geomagdata_mcp.server import create_server
from geomagdata_mcp.settings import Settings
from tests.synthetic import DS, OTHER, QUERY, SCALAR, Synthetic, setup


def test_full_client_workflow():
    async def run():
        fake = Synthetic()
        client, provider, settings = setup(fake)
        async with (
            client,
            create_connected_server_and_client_session(
                create_server(settings, provider),
            ) as session,
        ):
            tools = {item.name: item for item in (await session.list_tools()).tools}
            assert all(
                t.outputSchema
                and t.inputSchema
                and t.annotations.readOnlyHint
                and t.annotations.openWorldHint
                for t in tools.values()
            )
            expected = {
                "capabilities": ({"refresh": True}, lambda d: d["hapi_version"] == "3.2"),
                "list_datasets": (
                    {"search": "SYNTHETIC", "limit": 1},
                    lambda d: d["count"] == 2 and d["truncated"],
                ),
                "dataset_info": ({"dataset_id": DS}, lambda d: d["parameters"][1]["shape"] == [3]),
                "read_series": (
                    {"query": QUERY, "preview_size": 1},
                    lambda d: d["preview_truncated"] and d["quality"]["samples"] == 32,
                ),
                "quality_report": ({"query": QUERY}, lambda d: d["quality"]["fill_values"] == 1),
                "statistics": (
                    {"query": SCALAR, "ddof": 1},
                    lambda d: d["analysis"]["values"]["count"] == 32,
                ),
                "flag_anomalies": (
                    {"query": SCALAR},
                    lambda d: d["analysis"]["values"]["candidate_count"] == 1,
                ),
                "compare_series": (
                    {"left": SCALAR, "right": SCALAR | {"dataset_id": OTHER}},
                    lambda d: d["analysis"]["values"]["bias"] == -2,
                ),
                "observatories": (
                    {"search": "synthetic", "offset": 1},
                    lambda d: d["items"][0]["code"] == "SYN",
                ),
                "observatory_info": (
                    {"code": "syn"},
                    lambda d: (
                        d["geographic_locations"][0]["longitude"] == 356.7
                        and "excluded" not in json.dumps(d)
                    ),
                ),
                "measurement_report": (
                    {"query": SCALAR, "threshold": 3.5},
                    lambda d: d["metadata"] and d["anomalies"],
                ),
                "export_preview": (
                    {"query": QUERY | {"parameters": ["Original_Format"]}, "preview_size": 1},
                    lambda d: "'=synthetic" in d["text"],
                ),
            }
            if find_spec("scipy"):
                expected["spectrum"] = (
                    {"query": SCALAR, "nperseg": 16},
                    lambda d: d["analysis"]["values"]["point_count"] == 9,
                )
            assert set(tools) == {f"geomag_{name}" for name in expected}
            for name, (args, check) in expected.items():
                before = len(fake.calls)
                response = await session.call_tool("geomag_" + name, args)
                assert not response.isError, response
                assert check(response.structuredContent["data"]), response
                if name == "measurement_report":
                    assert len(fake.calls) - before == 1
            pres = await session.list_prompts()
            assert {p.name for p in pres.prompts} == {"discover_datasets", "analyze_measurements"}
            assert (await session.get_prompt("analyze_measurements")).messages
            resources = (await session.list_resources()).resources
            assert len(resources) == 2
            for resource in resources:
                assert (await session.read_resource(AnyUrl(str(resource.uri)))).contents
            fake.break_data = True
            bad = await session.call_tool("geomag_read_series", {"query": QUERY})
            assert bad.isError and bad.structuredContent["error"]["code"] == "schema_drift"
            good = await session.call_tool("geomag_read_series", {"query": QUERY})
            assert not good.isError and good.structuredContent["data"]["retrieval_complete"]
            absent = await session.call_tool("geomag_dataset_info", {"dataset_id": "zzz/PT1M/xyz"})
            assert absent.isError and absent.structuredContent["error"]["hapi_status"] == 1406
            for name, args in [
                ("geomag_dataset_info", {"dataset_id": "https://127.0.0.1/x"}),
                ("geomag_observatory_info", {"code": "../"}),
                ("geomag_read_series", {"query": QUERY | {"parameters": ["x"] * 9}}),
            ]:
                before = len(fake.calls)
                assert (await session.call_tool(name, args)).isError
                assert len(fake.calls) == before

    asyncio.run(run())


def test_stdio_subprocess():
    async def run():
        async with (
            stdio_client(
                StdioServerParameters(
                    command=sys.executable, args=["-m", "geomagdata_mcp", "serve"]
                ),
            ) as (reader, writer),
            ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=18)) as session,
        ):
            initialized = await session.initialize()
            assert initialized.protocolVersion == "2025-11-25"
            assert initialized.capabilities.tools is not None
            tools = await session.list_tools()
            assert len(tools.tools) == (13 if find_spec("scipy") else 12)
            for _ in range(2):
                result = await session.call_tool("geomag_capabilities")
                assert not result.isError
                assert result.structuredContent["data"]["live_refresh"] is False

    asyncio.run(run())


class Slow(Synthetic):
    def __init__(self):
        super().__init__()
        self.started = asyncio.Event()
        self.cancelled = asyncio.Event()

    async def __call__(self, request):
        if request.url.path == "/hapi/catalog":
            self.started.set()
            try:
                await asyncio.Event().wait()
            finally:
                self.cancelled.set()
        return super().__call__(request)


def test_client_cancellation():
    from mcp.types import CancelledNotification, CancelledNotificationParams, ClientNotification

    async def run():
        fake = Slow()
        client, provider, settings = setup(fake)
        async with (
            client,
            create_connected_server_and_client_session(
                create_server(settings, provider),
            ) as session,
        ):
            # Initialization consumes request ID 0. This is the first tool call.
            pending = asyncio.create_task(session.call_tool("geomag_list_datasets"))
            await asyncio.wait_for(fake.started.wait(), 3)
            await session.send_notification(
                ClientNotification(
                    CancelledNotification(
                        params=CancelledNotificationParams(requestId=1, reason="test cancellation"),
                    )
                )
            )
            await asyncio.wait_for(fake.cancelled.wait(), 3)
            with pytest.raises(McpError, match="Request cancelled"):
                await asyncio.wait_for(pending, 3)
            assert not (await session.call_tool("geomag_capabilities")).isError

    asyncio.run(run())


@pytest.mark.live
def test_live_wdc():
    async def run():
        args = {
            "dataset_id": "esk/PT1M/xyz",
            "start": "2020-01-01T00:00:00Z",
            "stop": "2020-01-01T00:03:00Z",
            "parameters": ["Field_Vector", "Original_Format"],
        }
        async with (
            stdio_client(
                StdioServerParameters(command=sys.executable, args=["-m", "geomagdata_mcp"]),
            ) as (reader, writer),
            ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=18)) as session,
        ):
            info = await session.initialize()
            assert info.capabilities.tools
            for name, params in (
                ("list_datasets", {"search": args["dataset_id"], "limit": 2}),
                ("dataset_info", {"dataset_id": args["dataset_id"]}),
                ("read_series", {"query": args, "preview_size": 1}),
                ("observatories", {"search": "esk", "limit": 5}),
                ("observatory_info", {"code": "esk"}),
            ):
                reply = await session.call_tool("geomag_" + name, params)
                assert not reply.isError, reply
                data = reply.structuredContent["data"]
                print(name, "ok", data.get("count", data.get("code", data.get("dataset_id", ""))))
                if name == "read_series":
                    assert data["quality"]["samples"] == 3
                    assert len(data["rows"]) == 1 and data["preview_truncated"]
                    print(json.dumps(data["provenance"], sort_keys=True))

            scalar = {k: v for k, v in args.items() if k != "parameters"}
            measured = await session.call_tool(
                "geomag_statistics",
                {
                    "query": scalar | {"parameter": "Field_Vector", "component": "x"},
                },
            )
            assert not measured.isError
            result = measured.structuredContent["data"]["analysis"]["values"]
            settings = Settings()
            await asyncio.sleep(settings.request_spacing)
            async with make_http(settings) as http:
                status, raw, _ = await Upstream(http, settings).get(
                    "/hapi/data",
                    {
                        "dataset": args["dataset_id"],
                        "start": args["start"],
                        "stop": args["stop"],
                        "parameters": "Field_Vector",
                        "format": "csv",
                    },
                )
            assert status == 200
            rows = list(csv.reader(raw.decode("utf-8").splitlines(), strict=True))
            assert len(rows) == 3 and all(len(row) == 4 for row in rows)
            assert rows[0][0] == args["start"] and rows[-1][0] < args["stop"]
            mean = sum(Decimal(row[1]) for row in rows) / len(rows)
            error = abs(Decimal(str(result["mean"])) - mean)
            assert result["count"] == 3 and error <= Decimal("1e-9")
            print(f"Independent live WDC CSV mean check: count=3, absolute delta={error} nT")

    asyncio.run(run())
