# Test evidence

Executed on 2026-12-06 on Linux x86_64. The 3.12 and 3.14 environments used
the repository's `uv.lock` (uv 0.13.13). The main scientific runtime was
MCP 1.30.0, HTTPX 0.28.1, Pydantic 2.14.4, NumPy 2.5.5 and SciPy 1.18.1
in the full environment. The CI workflow plans separate macOS and Windows
jobs. Results below are for the local working tree.

| Check | Command in the relevant environment | Exit | Observed |
| --- | --- | ---: | --- |
| Python 3.12.3 source, full extras | `pytest --cov --cov-report=term-missing --cov-report=json:/tmp/geomag-coverage.json -q` | 0 | 111 passed, 1 live case deselected, 16.00 s |
| Python 3.13.18 source, core | `python -m pytest -q` | 0 | 111 passed, 1 live case deselected, 9.09 s |
| Python 3.14.6 source, full extras | `python -m pytest -q` | 0 | 111 passed, 1 live case deselected, 8.57 s |
| Live WDC client and CSV cross-check | `pytest -o addopts= -m live -q -s` | 0 | 1 passed, 111 offline cases deselected, 18.28 s |
| Lint and formatting | `ruff check .`, `ruff format --check .` | 0 | Both passed |
| Type checking | `mypy` | 0 | 16 source files, no issues |
| Docs | `mkdocs build --strict` | 0 | Built the documentation site |
| Dependency advisory scan | `pip-audit --local --progress-spinner off` | 0 | No known vulnerabilities in audited dependencies; unpublished first-party package skipped |
| Static security | `bandit -r src -f json` | 0 | Zero findings |
| Distribution | `uv build --offline`, `twine check --strict dist/*`, `python scripts/verify_artifacts.py` | 0 | sdist and wheel passed; 46 source files and 21 wheel files inspected |
| Python 3.12.3 wheel, full extras | `python -m pytest -q`, `python scripts/smoke.py` | 0 | 111 passed, 1 live case deselected, 10.29 s; negotiated protocol and 13 tools |
| Python 3.12.3 wheel, core | `python -m pytest -q`, `python scripts/smoke.py` | 0 | 111 passed, 1 live case deselected, 6.71 s; negotiated protocol and 12 tools |
| Runtime-only wheel from outside checkout | `python scripts/smoke.py` | 0 | Negotiated protocol 2025-11-25 and listed 12 tools without development dependencies |
| Installed CLI and live probe | `geomagdata-mcp --help`, `--version`, `doctor`, `doctor --probe` | 0 | Help, version 0.1.0, valid diagnostics and live HAPI 3.2 capability response |
| Index review and scan | `git diff --cached --check`, `python scripts/scan_secrets.py` | 0 | 57 paths scanned, 0 findings; instruction XML and build environments excluded |
| Offline workflow example | `python -m examples.offline` | 0 | Synthetic catalog discovery, dataset info, and analysis ready over SDK session |
| Benchmark | `python -m scripts.benchmark` | 0 | [Timings and memory](performance.md) |

The coverage run recorded **95.80% statement coverage** (1,095/1,143),
**85.56% branch coverage** (243/284), and **93.76% combined coverage**.
No module exclusions were configured. Coverage.py default exclusions
accounted for 13 lines. The subprocess protocol path was run and verified
separately from the main-process coverage instrumentation.

## Live provider evidence

The official SDK subprocess negotiated `2025-11-25`. The WDC requests
checked catalog discovery (one Eskdalemuir dataset match), metadata,
observations, station search and the ESK station record. The live HAPI
request returned three samples at 20:19:51 UTC for
`esk/PT1M/xyz` on `[2020-01-01T00:00:00Z, 2020-01-01T00:03:00Z)`,
using `format=json`, `include=header`, and
`parameters=Field_Vector,Original_Format`. The WDC reported HAPI 3.2,
XYZ orientation and nT for all three vector components. The normalized
observation digest was
`51b441ae4259da7abe5c3b05813a0d0a19ae8b167f373b7ee8ebca0ec8839e3f`.
A separate `format=csv` request for `Field_Vector` produced three rows.
Independent Decimal arithmetic over the CSV x-component agreed with the
MCP statistical mean, with absolute difference **0.0 nT** against a
(10^{-9}) nT tolerance. No observations were retained as fixtures.

## Synthetic workflow output

```json
{
  "data_origin": "synthetic",
  "dataset": "syn/PT1M/xyz",
  "parameter": "Field_Vector",
  "count": 32,
  "mean": 0.96875,
  "candidate_count": 1,
  "vector_fill_values": 1
}
```

GitHub workflow YAML was parsed locally. The exact GitHub account was
verified, and the repository lookup found no existing target. The local Git
author is unset, so there is no commit or associated GitHub Actions run.
