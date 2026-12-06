# Edinburgh WDC provider contract

Direct HTTPS probes on 2026-12-06 used `https://wdcapi.bgs.ac.uk`. The
[OpenAPI document](https://wdcapi.bgs.ac.uk/openapi.json), [WDC guide](https://wdc.bgs.ac.uk/how-to-guide#hapi),
and [HAPI 3.2 specification](https://github.com/hapi-server/data-specification/blob/master/hapi-3.2.0/HAPI-data-access-spec-3.2.0.md)
define the supported surfaces. Every registered integration uses GET.

| Path | Verified parameters | Observed HTTP and response | Limits or usage |
| --- | --- | --- | --- |
| `/hapi/capabilities` | none | 200, HAPI 3.2, 1200, outputFormats csv and json | Used explicitly for refresh |
| `/hapi/about` | none | 200, HAPI 3.2, 1200, WDC ID and service description | Evidence only |
| `/hapi/catalog` | none | 200, 1200, 5,186 entries at discovery, each with id and title | Full response cached, local search/pagination |
| `/hapi/info` | `dataset=esk/PT1M/xyz` | 200, 1200, time coverage, cadence, parameters and source fields | Complete metadata requested |
| `/hapi/info` | `dataset=zzz/PT1M/xyz` | 400, HAPI 1406 | `not_found` |
| `/hapi/data` | `dataset=esk/PT1M/xyz`, `start=2020-01-01T00:00:00Z`, `stop=2020-01-01T00:03:00Z`, `parameters=Field_Vector`, `format=json`, `include=header` | 200, 1200, metadata and three nested rows `[time, [x,y,z]]` | Header compared to info before analysis |
| `/hapi/data` | Same interval and parameter, `format=csv` | 200, three flattened rows | Verified only, server retrieves JSON |
| `/hapi/data` | Same interval, `parameters=x,z` | 400, 1401 | `unsupported_parameter`. Use the exact parameter name and select a component locally |
| `/hapi/data` | Same dataset, before coverage or a two-second window between minute samples | 400/1405 or 200/1201 respectively | `invalid_query` or `no_data` |
| `/metadata/observatory-metadata` | `historical_instruments=false` | 200, `data` array with attributes, locations and related records | About 1.1 MB at discovery, projected to station summary before caching |
| `/metadata/observatory-metadata/{observatory}` | `esk` or `ESK`, `historical=false` | 200, attributes and location records. Unknown `zzz` returned 404 | Only allowlisted three-character IAGA codes and projected fields |

JSON without `include=header` returned only a `data` field for the successful
sample. The client requests a header to validate status, exact names, types,
column order, component order, units and fills. Responses outside the requested
interval, mismatched vector shape, and interrupted or malformed bodies produce
typed failures. HAPI 1407, 1408, 1409 and 1410–1411 have documented mappings
with synthetic tests where applicable. The upstream message body is omitted
from public errors. A recognized request ID and available status codes are
preserved.

The guide publishes general request duration limits and points to
`maxRequestDuration` in each dataset. The live minute example declared `P2Y`.
The K-index example declared `P100Y`, which differs from the guide's general
K-index limit. The client's lower sample cap and dataset coverage checks apply
before a request. The client does not probe large requests or rate limits.
A numeric global rate quota and server-side handling of every HAPI time or
duration syntax remain unknown. Scientific calculations refuse partial streams.

The SDK smoke test verified both `Field_Vector` and `Original_Format` in the
same three-sample request. See the [test evidence](test-evidence.md) for the
observed result. Station tool responses exclude personal names, addresses,
contact fields, and instrument serial numbers. Validity strings retain the
provider's spelling and timezone omissions. Longitude is source-native
(ESK used 356.794 degrees). Site elevation units and geomagnetic coordinates
are null in this adapter.
