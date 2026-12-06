# Final audit test report

Executed on 2026-12-06 on Linux x86_64. The baseline came from the exact
initial 57-path index. The candidate was built with uv 0.13.13, locked
dependencies, and Hatchling 1.33.0. Runtime values include MCP 1.30.0,
HTTPX 0.28.1, NumPy 2.5.5, Pydantic 2.14.4 and, when selected, SciPy 1.18.1.

| Check | Command or method | Exit | Result |
| --- | --- | ---: | --- |
| Clean baseline wheel | `python -m pytest -q`, `python scripts/smoke.py` | 0 | 111 passed, one live case deselected, 12.22 s; 13 tools |
| Python 3.12.3 final source with extras | `python -m pytest -q --cov --cov-report=term --cov-report=json` | 0 | 127 passed, one live case deselected, 23.97 s |
| Python 3.13.18 final source, core | `python -m pytest -q` | 0 | 127 passed, one live case deselected, 12.02 s |
| Python 3.14.6 final source with extras | `python -m pytest -q` | 0 | 127 passed, one live case deselected, 11.96 s |
| Final wheel, full extras, outside checkout | `python -m pytest -c pyproject.toml -q tests` using the project's settings, plus installed CLI smoke | 0 | 127 passed, one live case deselected, 10.50 s; 13 tools |
| Final sdist, core, outside checkout | `uv pip install --no-deps --no-build-isolation` of the sdist, then `python scripts/smoke.py` | 0 | Negotiated `2025-11-25`; 12 tools |
| Live final installed wheel | Isolated `pytest -o addopts= -m live -q -s tests/test_mcp.py` | 0 | 1 passed, 3 offline cases deselected, 9.27 s |
| Controlled certificate check | Installed HTTPX client factory against ephemeral loopback TLS | 0 | Rejected an untrusted local certificate |
| Import isolation | Audit hook rejecting socket connects and DNS during installed CLI import | 0 | No network during import |
| Ruff, mypy and docs | `ruff check .`, `ruff format --check .`, `mypy`, `mkdocs build --strict` | 0 | 17 source files type-checked, docs built |
| GitHub workflow lint | `actionlint -no-color .github/workflows/*.yml` | 0 | All staged workflow definitions passed local lint |
| Static analysis | `bandit -r src -f json` | 0 | Zero findings |
| Dependency advisories | `pip-audit --strict --disable-pip --no-deps` on 108 exact registry pins, and `pip-audit --local --skip-editable` | 0 | No known vulnerabilities in either scope. The installed scan omitted the editable first-party package. |
| License/citation and SBOM | `reuse lint`, CFF 1.2.0 schema validation, CycloneDX 1.6 schema validation | 0 | MIT, valid citation metadata and 31 resolved runtime components |
| Redacted secret tests | Local staged signature scan and Gitleaks 8.30.1 against the staged snapshot | 0 | Zero candidate findings. An isolated synthetic-only control produced one expected detection. |
| Package build and inspection | `python -m build --no-isolation` twice, `twine check --strict dist/*`, `python scripts/verify_artifacts.py` | 0 | 64 source members and 23 wheel members inspected; byte-identical repeat builds in the same locked environment |
| Synthetic benchmark | `python -m scripts.benchmark` | 0 | [Audit benchmark results](docs/performance.md#audit-rerun) |

The production coverage run measured **96.72% statements** (1,209/1,250),
**86.94% branches** (273/314), and **94.76% combined coverage**. Real subprocess
coverage was enabled. Coverage.py applied 13 default excluded lines. The
first instrument-free subprocess run recorded 84.94% branches. Its
subprocess behaviors were already tested, then included in measured results
through coverage.py's subprocess instrumentation.

## Live reference check

At 20:54:00 UTC, the final installed wheel negotiated MCP `2025-11-25` and
retrieved three Eskdalemuir `esk/PT1M/xyz` observations for the half-open
interval `[2020-01-01T00:00:00Z, 2020-01-01T00:03:00Z)`. The JSON
request selected `Field_Vector,Original_Format` and retained the WDC
citation URL. A separate WDC CSV request for `Field_Vector` supplied the
reference for a Decimal mean. The absolute difference was **0.0 nT**,
with tolerance `1e-9` nT. Normalized digest
`51b441ae4259da7abe5c3b05813a0d0a19ae8b167f373b7ee8ebca0ec8839e3f`.
Measurement values were excluded from the repository.

## Artifact SHA-256

| Artifact | SHA-256 |
| --- | --- |
| `geomagdata_mcp-0.1.0-py3-none-any.whl` | `3f99f2dca04495ddc07f5f8755da99cf62e0ee0d06d4d824ccef95857edafdc6` |
| `geomagdata_mcp-0.1.0.tar.gz` | `a9e70165c22205079220c57e700717f478c23842c3f4001cab8c4eaece52e6ca` |

Hosted GitHub Actions, GitHub security settings, and macOS and Windows
execution remain unverified. The target repository was absent at lookup
and there is no local or remote commit SHA. See [GitHub status](GITHUB_SECURITY_STATUS.md).
