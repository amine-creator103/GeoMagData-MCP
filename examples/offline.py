"""Discover and analyze synthetic measurements over a real offline MCP session."""

import asyncio
import json

from mcp.shared.memory import create_connected_server_and_client_session

from geomagdata_mcp.server import create_server
from tests.synthetic import SCALAR, Synthetic, setup


async def main() -> None:
    client, provider, settings = setup(Synthetic())
    async with (
        client,
        create_connected_server_and_client_session(
            create_server(settings, provider),
        ) as session,
    ):

        async def data(name: str, args: dict) -> dict:
            result = await session.call_tool("geomag_" + name, args)
            if result.isError or result.structuredContent is None:
                raise RuntimeError(result)
            return result.structuredContent["data"]

        catalog = await data("list_datasets", {"search": "Synthetic A"})
        dataset = catalog["items"][0]["id"]
        info = await data("dataset_info", {"dataset_id": dataset})
        report = await data(
            "measurement_report",
            {
                "query": SCALAR | {"dataset_id": dataset},
                "threshold": 3.5,
            },
        )
        print(
            json.dumps(
                {
                    "data_origin": "synthetic",
                    "dataset": dataset,
                    "parameter": info["parameters"][1]["name"],
                    "count": report["analysis"]["values"]["count"],
                    "mean": report["analysis"]["values"]["mean"],
                    "candidate_count": report["anomalies"]["values"]["candidate_count"],
                    "vector_fill_values": report["quality"]["fill_values"],
                },
                indent=2,
            )
        )


if __name__ == "__main__":
    asyncio.run(main())
