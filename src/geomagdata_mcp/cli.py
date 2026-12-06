import argparse
import asyncio
import json
from importlib.metadata import version

from geomagdata_mcp import __version__
from geomagdata_mcp.errors import GeoError
from geomagdata_mcp.http import Upstream, make_http
from geomagdata_mcp.provider import WDCProvider
from geomagdata_mcp.science import spectrum_available
from geomagdata_mcp.server import create_server
from geomagdata_mcp.settings import Settings
from geomagdata_mcp.transport import configure_stdio_logging


async def doctor(probe: bool) -> int:
    settings = Settings()
    status = {
        "version": __version__,
        "mcp_sdk": version("mcp"),
        "transport": "stdio",
        "spectrum": spectrum_available(),
        "provider_probe": "not_requested",
    }
    if probe:
        try:
            async with make_http(settings) as client:
                hapi, formats = await WDCProvider(
                    Upstream(client, settings), settings
                ).capabilities()
            status.update(provider_probe="ok", hapi=hapi, provider_formats=",".join(formats))
        except GeoError as exc:
            print(
                json.dumps({**status, "provider_probe": "failed", "error": exc.result.model_dump()})
            )
            return 1
    print(json.dumps(status))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="geomagdata-mcp", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("serve", help="Run the local stdio MCP server.")
    diagnostic = commands.add_parser("doctor", help="Print a JSON diagnostic.")
    diagnostic.add_argument("--probe", action="store_true", help="Check live WDC capabilities.")
    args = parser.parse_args()
    if args.command == "doctor":
        return asyncio.run(doctor(args.probe))
    configure_stdio_logging()
    create_server().run(transport="stdio")
    return 0
