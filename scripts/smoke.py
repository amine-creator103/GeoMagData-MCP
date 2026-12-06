"""Run an offline MCP handshake against the installed CLI entry point."""

import asyncio
import json
import shutil
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    command = shutil.which("geomagdata-mcp")
    if command is None:
        raise SystemExit("geomagdata-mcp is missing from PATH")
    async with (
        stdio_client(StdioServerParameters(command=command, args=["serve"])) as (reader, writer),
        ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=18)) as session,
    ):
        initialized = await session.initialize()
        result = await session.call_tool("geomag_capabilities")
        if result.isError or result.structuredContent is None:
            raise RuntimeError(result)
        print(
            json.dumps(
                {
                    "protocol": initialized.protocolVersion,
                    "tools": len(result.structuredContent["data"]["tools"]),
                }
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
