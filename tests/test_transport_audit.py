"""Bounded local checks against the real installed CLI and SDK."""

import asyncio
import json
import sys
from datetime import timedelta

import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from geomagdata_mcp.transport import MAX_FRAME_BYTES

MARKER = "synthetic-audit-private-marker"
INITIALIZE = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-11-25",
        "capabilities": {},
        "clientInfo": {"name": "audit", "version": "1"},
    },
}


def wire(message):
    return json.dumps(message).encode() + b"\n"


@pytest.mark.parametrize(
    "bad_frame",
    [
        b" " * MAX_FRAME_BYTES + b"\n",
        b"\xff\n",
    ],
)
def test_rejects_bad_framing_and_closes(bad_frame):
    async def run():
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "geomagdata_mcp",
            "serve",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        output, error = await asyncio.wait_for(proc.communicate(bad_frame + wire(INITIALIZE)), 12)
        assert proc.returncode == 0 and output == b""
        assert b"Closing stdio session" in error

    asyncio.run(run())


def test_local_stdio_unknown_method_and_malformed_message():
    async def run():
        proc = await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "geomagdata_mcp",
            "serve",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            proc.stdin.write(wire(INITIALIZE))
            await proc.stdin.drain()
            initialized = json.loads(await asyncio.wait_for(proc.stdout.readline(), 12))
            assert initialized["result"]["protocolVersion"] == "2025-11-25"
            proc.stdin.write(wire({"jsonrpc": "2.0", "method": "notifications/initialized"}))
            proc.stdin.write((f'{{"bad":"{MARKER}"' + "\n").encode())
            proc.stdin.write(
                wire(
                    {
                        "jsonrpc": "2.0",
                        "id": 2,
                        "method": "audit/nonexistent",
                        "params": {"value": MARKER},
                    }
                )
            )
            await proc.stdin.drain()
            replies = [
                json.loads(await asyncio.wait_for(proc.stdout.readline(), 12)) for _ in range(2)
            ]
            assert any(reply.get("id") == 2 and "error" in reply for reply in replies)
            assert any(reply.get("method") == "notifications/message" for reply in replies)
            assert MARKER not in json.dumps(replies)
        finally:
            output, stderr = await asyncio.wait_for(proc.communicate(), 12)
        assert proc.returncode == 0 and output == b""
        assert MARKER.encode() not in stderr

    asyncio.run(run())


def test_tool_error_redacts_input_and_keeps_session_available():
    async def run():
        async with (
            stdio_client(
                StdioServerParameters(
                    command=sys.executable,
                    args=["-m", "geomagdata_mcp", "serve"],
                )
            ) as (reader, writer),
            ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=15)) as session,
        ):
            await session.initialize()
            replies = [
                await session.call_tool("audit_unavailable_" + MARKER),
                await session.call_tool("geomag_dataset_info", {"dataset_id": MARKER}),
            ]
            assert all(reply.isError and MARKER not in reply.model_dump_json() for reply in replies)
            for _ in range(2):
                assert not (await session.call_tool("geomag_capabilities")).isError

    asyncio.run(run())


def test_duplicate_request_id_is_stopped_before_sdk():
    from io import BytesIO

    from geomagdata_mcp.transport import BoundedInput

    frame = wire(INITIALIZE)
    reader = BoundedInput(BytesIO(frame * 2))
    assert reader.readline() == frame.decode()
    assert reader.readline() == reader.readline() == ""
