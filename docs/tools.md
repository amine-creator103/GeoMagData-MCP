# Tool reference

All tools are read-only. Tool results use schema `1.0` and carry either
`data` or a typed `error`. Provider and application failures also set the MCP
error flag. The SDK rejects invalid inputs before any upstream request.

| Tool | Inputs and result |
| --- | --- |
| `geomag_capabilities` | `{"refresh":false}` lists active tools, limits, and tested HAPI formats. Set refresh to true for a live check. |
| `geomag_list_datasets` | `{"search":"Eskdalemuir","offset":0,"limit":5}` returns a case-insensitive, ID-sorted page and match count. |
| `geomag_dataset_info` | `{"dataset_id":"esk/PT1M/xyz"}` returns exact parameter names, coverage, source metadata, and attribution. |
| `geomag_read_series` | Takes a series `query` and optional `preview_size`. Returns rows in provider order, selected parameter metadata, quality and provenance. |
| `geomag_quality_report` | Takes a series `query`. Returns size, usable rows, fill/invalid/null cell counts, duplicates, backward steps and supported gap counts. |
| `geomag_statistics` | Takes a scalar `query` and `ddof` of 0 or 1. Returns finite descriptive statistics in source units. |
| `geomag_flag_anomalies` | Takes a scalar `query`, threshold (default 3.5) and preview size. Counts all candidates and returns a preview of their timestamps and scores. |
| `geomag_compare_series` | Takes scalar `left` and `right` queries. Returns exact paired results, left-minus-right bias and alignment counts. |
| `geomag_spectrum` | Takes a scalar `query`, `nperseg` (16–2048, default 128) and preview size. Returns one-sided Welch density and parameters when the spectrum extra is installed. |
| `geomag_observatories` | `{"search":"esk","offset":0,"limit":10}` searches IAGA codes and station names. |
| `geomag_observatory_info` | `{"code":"ESK"}` gives observatory name, source locations, validity and acknowledgement when available. |
| `geomag_measurement_report` | Takes a scalar `query`, `ddof`, optional threshold and preview size. Returns metadata, quality and analyses from one data request. |
| `geomag_export_preview` | Takes a series `query`, `format` of csv or json and preview size. Returns text, column metadata and provenance. |

Example series query for read, quality or export:

```json
{
  "query": {
    "dataset_id": "esk/PT1M/xyz",
    "start": "2020-01-01T00:00:00Z",
    "stop": "2020-01-01T00:03:00Z",
    "parameters": ["Field_Vector"]
  },
  "preview_size": 2
}
```

For statistics and related tools, supply `parameter: "Field_Vector"` and
`component: "x"` in place of `parameters`. Component indices are zero-based
and useful when names are unavailable or ambiguous. Omit the component for a
source scalar. A comparison uses two such scalar queries. The three-minute
example is too short for Welch PSD. Inspect coverage and request at least
`nperseg` observations from a gap-free interval for that tool.

## Limits and output

Pages allow 1–100 entries. Each series request allows 1–8 parameter names and
32 total components. Previews allow 0–200 rows or points. Large row previews
also have a 96 KiB UTF-8 row JSON budget. A shortened preview carries
`preview_truncated`; analyses use every applicable retrieved sample. A
successful retrieval denotes a complete response from the provider for the
bounded request. Use the separate quality counts to assess gaps and presence
of valid values. CSV uses standard quoting, CRLF lines, empty null scalar
fields and JSON array cells for vectors. Formula-like text cells receive an
apostrophe prefix. JSON preview preserves normalized JSON values.

Missing and invalid numeric measurements become null. Source zeroes and
negative values stay numeric. Vector element units follow declared order.
Metadata strings may originate upstream. Geographic coordinates stay in
source conventions. The WDC K index can carry a source nT label, which is
preserved in provenance with a warning. Its analytical unit is null.

Errors include `invalid_query`, `not_found`, `unsupported_parameter`,
`no_data`, `schema_drift`, `partial`, `incompatible`, `timeout`,
`rate_limit`, `limit`, `upstream`, and `unavailable`. Inspect metadata for
input errors, choose a shorter range for limit errors, and use the client
retry policy only when the result is retryable. A successful HTTP response
can carry a HAPI no-data status.

Resources `geomag://guide/interpretation` and `geomag://guide/citation` are
local text. Prompts `discover_datasets` and `analyze_measurements` provide
metadata, quality and provenance guidance.
