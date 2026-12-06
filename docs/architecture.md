# Architecture

```text
MCP client -> SDK FastMCP stdio -> typed tool handlers -> service/science
                                                    -> Provider interface
                                                       -> WDC HAPI and station adapters
                                                          -> bounded HTTPS client
                                                          -> in-memory metadata cache
```

`create_server()` wires the SDK lifespan, tools, resources and prompts.
`WDCProvider` implements the independent provider protocol. `make_http()`
creates a pooled client. Use an injected `httpx.AsyncClient` and deterministic
mock transport to test integration without network access.
`models`, `timeaxis`, `parsing`, `quality` and `science` isolate domain
logic from I/O. The science API accepts a normalized float64 scalar array and
integer-nanosecond times. Read-series preserves explicit vector structure.

The default client has two active network slots, one request start per second,
a 24-second deadline per upstream call, and at most two attempts. The MCP
service admits four active tool calls and limits each call to 60 seconds.
The metadata-only cache has 32 entries and a 15-minute TTL, with fixed lock
stripes for concurrent loads. Indexes are projected before caching. Failed
responses and raw observations are ephemeral.

Calendar dates normalize to UTC with up to nine fractional digits unchanged.
Time keys preserve nanoseconds independently of Python datetime
microseconds. Leap seconds, ordinal dates, zone-less times, and precision
beyond nine digits are rejected. Coverage and the query stop are exclusive.
Cadence gap estimates use only observed interior steps on a verified grid.
Month/year cadences are calendar durations with no fixed-rate inference.

The lockfile resolves the complete dependency graph and hashes on Python
3.12–3.14, including platform selectors for native NumPy, SciPy and Pydantic
wheels and OS-specific tooling. Use `uv sync --locked --all-extras` for the
development environment and `uv sync --locked --no-dev` for core runtime.
Use `uv lock --upgrade` only with review and validation. PyPI-style
installation resolves published compatibility ranges. This repository ships
a local, stdio-only server. Streamable HTTP is deferred pending a hardened
and independently tested deployment design.

The CLI additionally bounds each input frame at 64 KiB and each session
at 4,096 unique request IDs. Invalid UTF-8, an oversized frame or an exhausted
request-ID ledger closes the connection. Requests may be retried through a
new local session when appropriate. WDC delays reported by Retry-After hold
a bounded local cooldown of up to 15 minutes.
