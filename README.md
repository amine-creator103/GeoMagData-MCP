# GeoMagData MCP

GeoMagData MCP gives local MCP clients read-only access to geomagnetic observations
and observatory metadata from the World Data Centre for Geomagnetism, Edinburgh.
Use it to discover time series, inspect their scientific metadata, check data
quality, and analyze short historical intervals with recorded provenance.

This is an independent project. It supports research and exploratory analysis.
Use official services for navigation, alerts, and operational space weather.

| Capability | Availability |
| --- | --- |
| HAPI catalog, metadata, JSON data, and station metadata | Verified against Edinburgh WDC |
| Quality, statistics, modified z-score, exact comparison, report, CSV/JSON preview | Available with core install |
| Welch power spectral density | Available with the `spectrum` extra |
| MCP stdio, resources, prompts, structured results | Verified with the official Python client |
| Streamable HTTP, other providers, geomagnetic station coordinates | Unavailable |

## Install locally

From a checkout of this repository, with Python 3.12–3.14 and [uv](https://docs.astral.sh/uv/):

```sh
uv sync --locked --no-dev --no-default-groups
uv run --no-sync geomagdata-mcp --version
uv run --no-sync geomagdata-mcp doctor
uv run --no-sync geomagdata-mcp doctor --probe
```

Add `--extra spectrum` to the sync command for Welch PSD. A standard virtual
environment also works with `python -m pip install .` or
`python -m pip install '.[spectrum]'`. The default `serve` command speaks MCP
on stdio. Configure your client to launch the absolute path to
`.venv/bin/geomagdata-mcp` with argument `serve`.

```sh
codex mcp add geomagdata -- "$PWD/.venv/bin/geomagdata-mcp" serve
```

See [client setup](docs/clients.md) for Claude Desktop, Claude Code, and VS Code.

## Try it

Ask your client to find Eskdalemuir minute means in XYZ orientation, inspect
the measurement metadata, and summarize the first three minutes of
2020-01-01 UTC for the `x` component of `Field_Vector`. Ask it to include
declared units, fill counts, the source request, and any observed cadence gaps.

For a synthetic workflow with no upstream requests, run
`uv run --no-sync python -m examples.offline` after installing the project.
The example uses a real SDK session and produces synthetic data only.

Requests use an inclusive start and exclusive stop. Defaults cap retrieval at
10,000 samples, 32 selected components, 4 MiB per upstream response, and up to
200 preview rows. Analysis uses all retrieved samples that meet the algorithm's
requirements. Results label shortened previews. Check data coverage,
coordinate conventions, source-specific terms, and quality before analysis.

The Edinburgh WDC, British Geological Survey, and contributing observatories
provide the observations. Follow the [WDC usage guide and acknowledgements](https://wdc.bgs.ac.uk/how-to-guide)
and each dataset's terms. The [MIT license](LICENSE) covers the software.

[Tool reference](docs/tools.md) · [Provider contract](docs/api-contract.md) ·
[Scientific validation](docs/scientific-validation.md) · [Security reporting](SECURITY.md) ·
[Contributing](CONTRIBUTING.md)
