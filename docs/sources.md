# Sources and project scope

Reviewed 2026-12-06. Endpoint behavior and request details are in the
[provider contract](api-contract.md).

- The Edinburgh WDC describes the archive, contributing observatories, usage
  and acknowledgements. The HAPI `about` response explicitly declared that
  the provider serves definitive data. The guide identifies XYZ, HDZ and
  original orientation for each relevant dataset. The software reports
  unknown conventions as null and preserves per-component units.
  [WDC about](https://wdc.bgs.ac.uk/about) · [WDC guide](https://wdc.bgs.ac.uk/how-to-guide)
- BGS requests considerate API use and reserves the right to rate-limit or
  block high-volume clients. Consult source-specific conditions. The live
  `esk/P1M/original` metadata included a scientific/academic-use condition.
  Its source notes may also identify baseline corrections. The repository
  includes synthetic fixtures only. Credit contributing observatories with
  the source's acknowledgement link.
  [BGS API fair use](https://www.bgs.ac.uk/technologies/web-services/api/) ·
  [Eskdalemuir acknowledgements](https://wdcapi.bgs.ac.uk/acknowledgements/esk)
- The upstream contract follows HAPI 3.2. The app uses the official MCP Python
  SDK 1.30.0 FastMCP server, lifespan, tool schema and stdio primitives.
  Installed SDK support includes `2024-11-05`, `2025-03-26`, `2025-06-18`, and
  `2025-11-25`. The official client negotiated `2025-11-25` in testing.
  [HAPI specification](https://github.com/hapi-server/data-specification/blob/master/hapi-3.2.0/HAPI-data-access-spec-3.2.0.md) ·
  [MCP SDK](https://github.com/modelcontextprotocol/python-sdk) ·
  [MCP transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports)
- INTERMAGNET offers distinct datasets, component conventions and conditions.
  Its API was reviewed for scope. This release integrates Edinburgh WDC's
  separate API. [INTERMAGNET GIN](https://imag-data.bgs.ac.uk/GIN_V1/) ·
  [INTERMAGNET data access](https://intermagnet.org/data_download)

## Related projects

The official MCP registry v0.1 API returned no latest name match for `bgs`,
one geomagnetic storm listing for `geomag`, and space weather listings for
`spaceweather`. `hapi` returned unrelated and ambiguous name matches in its
first page. This was a limited keyword search.
[Official MCP Registry](https://registry.modelcontextprotocol.io/)

| Project | Focus |
| --- | --- |
| [HAPI Python client](https://github.com/hapi-server/client-python) | General Python client for HAPI time series |
| [HAPI Data Explorer](https://hapi-server.org/servers/) | Interactive browsing and retrieval across HAPI providers |
| [WDC Kyoto HAPI examples](https://github.com/WDC-Kyoto/hapi-examples) | Notebook examples for Kyoto geomagnetic indices |
| [spaceweather-mcp](https://github.com/hoon1983/spaceweather-mcp) | Space weather and geomagnetic conditions from several public sources |
| GeoMagData MCP | Bounded Edinburgh WDC observations, source metadata, explicit quality checks, and reproducible analysis over local MCP |
