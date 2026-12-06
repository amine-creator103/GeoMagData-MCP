import asyncio
import json

import httpx

from geomagdata_mcp.cli import doctor, main
from tests.synthetic import Synthetic, hapi


def test_diagnostics_and_entrypoint(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["geomagdata-mcp", "doctor"])
    assert main() == 0
    status = json.loads(capsys.readouterr().out)
    assert status["transport"] == "stdio" and status["provider_probe"] == "not_requested"


def test_diagnostic_probe_success(monkeypatch, capsys):
    monkeypatch.setattr(
        "geomagdata_mcp.cli.make_http",
        lambda _: httpx.AsyncClient(
            transport=httpx.MockTransport(Synthetic()),
        ),
    )
    assert asyncio.run(doctor(True)) == 0
    status = json.loads(capsys.readouterr().out)
    assert status["provider_probe"] == "ok" and status["hapi"] == "3.2"


def test_diagnostic_probe_failure(monkeypatch, capsys):
    monkeypatch.setattr(
        "geomagdata_mcp.cli.make_http",
        lambda _: httpx.AsyncClient(
            transport=httpx.MockTransport(lambda _: httpx.Response(400, json=hapi(1406))),
        ),
    )
    assert asyncio.run(doctor(True)) == 1
    status = json.loads(capsys.readouterr().out)
    assert status["error"]["code"] == "not_found"


def test_secret_scanner_signatures():
    import re

    from scripts.scan_secrets import PATTERNS

    cases = {
        "GitHub token": b"gh" + b"p_" + b"A" * 36,
        "private key": b"-----BEGIN " + b"PRIVATE KEY-----",
        "AWS access key": b"AK" + b"IA" + b"A" * 16,
    }
    for label, sample in cases.items():
        assert re.search(PATTERNS[label], sample)
        assert re.search(PATTERNS[label], b"redacted") is None


def test_export_formula_prefixes():
    from geomagdata_mcp.service import spreadsheet_cell

    for prefix in ("=", "+", "-", "@", "＝", "＋", "－", "＠"):
        assert spreadsheet_cell(f" {prefix}text") == f"' {prefix}text"
    assert spreadsheet_cell(-2.0) == -2.0
