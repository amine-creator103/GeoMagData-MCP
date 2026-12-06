"""Synthetic HAPI shapes, station names and sample values for deterministic tests."""

import json
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from geomagdata_mcp.http import Upstream
from geomagdata_mcp.provider import WDCProvider
from geomagdata_mcp.settings import Settings

BASE = datetime(2020, 1, 1, tzinfo=UTC)
LO = "2020-01-01T00:00:00Z"
HI = "2020-01-01T00:32:00Z"
DS = "syn/PT1M/xyz"
OTHER = "alt/PT1M/xyz"
TIME = {"name": "Time", "type": "isotime", "units": "UTC", "length": 20, "fill": None}
VECTOR = {
    "name": "Field_Vector",
    "type": "double",
    "size": [3],
    "units": ["nT"] * 3,
    "vectorComponents": ["x", "y", "z"],
    "fill": "99999.0",
}
FORMAT = {"name": "Original_Format", "type": "string", "length": 18, "fill": None}
SYNTHETIC_INFO = {
    "startDate": LO,
    "stopDate": "2020-01-02T00:00:00Z",
    "cadence": "PT1M",
    "timeStampLocation": "begin",
    "maxRequestDuration": "P1D",
    "parameters": [TIME, VECTOR, FORMAT],
    "description": "<em>Synthetic</em> dataset\u202e for testing",
}
QUERY = {"dataset_id": DS, "start": LO, "stop": HI, "parameters": ["Field_Vector"]}
SCALAR = {"dataset_id": DS, "start": LO, "stop": HI, "parameter": "Field_Vector", "component": "x"}


def at(minute: int) -> str:
    return (BASE + timedelta(minutes=minute)).isoformat().replace("+00:00", "Z")


def hapi(code: int = 1200, **data: Any) -> dict[str, Any]:
    return {"HAPI": "3.2", "status": {"code": code}, **data}


def record(code: str) -> dict[str, Any]:
    return {
        "attributes": {
            "observatory_iaga_code": code,
            "name": "Synthetic Station",
            "acknowledgement": "Synthetic",
            "email": "excluded@example.invalid",
        },
        "locations": [
            {
                "latitude": "55.5",
                "longitude": "356.7",
                "elevation": "245",
                "valid_from": "2000-01-01T00:00:00",
                "valid_to": None,
                "geodetic_datum": "WGS 84",
            }
        ],
        "persons": [{"given_name": "Excluded"}],
    }


class Synthetic:
    def __init__(self) -> None:
        self.calls: list[httpx.Request] = []
        self.break_data = False

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path = request.url.path
        dataset = request.url.params.get("dataset")
        if path == "/hapi/capabilities":
            payload = hapi(outputFormats=["csv", "json"])
        elif path == "/hapi/catalog":
            payload = hapi(
                catalog=[{"id": DS, "title": "Synthetic A"}, {"id": OTHER, "title": "Synthetic B"}]
            )
        elif path == "/hapi/info":
            if dataset not in {DS, OTHER}:
                return httpx.Response(400, json=hapi(1406))
            payload = hapi(**SYNTHETIC_INFO)
        elif path == "/hapi/data":
            if self.break_data:
                self.break_data = False
                return httpx.Response(200, content=b'{"data":[')
            names = request.url.params["parameters"].split(",")
            assert request.url.params["include"] == "header"
            parameters = [p for p in [VECTOR, FORMAT] if p["name"] in names]
            rows = []
            for i in range(32):
                if request.url.params["start"] <= at(i) < request.url.params["stop"]:
                    value = float(i % 5 - 2) if i != 18 else 35.0
                    value += 2.0 if dataset == OTHER else 0.0
                    fields = {
                        "Field_Vector": [value, 99999.0 if i == 3 else 0, -1],
                        "Original_Format": "=synthetic",
                    }
                    rows.append([at(i), *(fields[p["name"]] for p in parameters)])
            payload = hapi(**(SYNTHETIC_INFO | {"parameters": [TIME, *parameters], "data": rows}))
        elif path == "/metadata/observatory-metadata":
            payload = {"data": [record("SYN"), record("ALT")]}
        elif path == "/metadata/observatory-metadata/SYN":
            payload = record("SYN")
        else:
            return httpx.Response(404, json={"msg": "Not found"})
        return httpx.Response(
            200, content=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}
        )


def setup(fake: Synthetic) -> tuple[httpx.AsyncClient, WDCProvider, Settings]:
    settings = Settings(request_spacing=0)
    client = httpx.AsyncClient(transport=httpx.MockTransport(fake))
    return client, WDCProvider(Upstream(client, settings), settings), settings
