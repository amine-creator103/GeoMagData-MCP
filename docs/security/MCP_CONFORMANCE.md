# MCP stdio security and compatibility

The installed and pinned official SDK is 1.30.0. Tests negotiated
`2025-11-25` over the CLI's UTF-8 newline-delimited stdio. The producer and
consumer share no HTTP server or HTTP authentication context.

| Case | Verification and result |
| --- | --- |
| Initialize and negotiate | Real SDK subprocess obtained the documented revision, capabilities and tool schemas. |
| Discovery and execution | SDK client exercised all 12 core tools and optional Welch PSD in the full environment. Tools return bounded read-only results and annotations correspond to the actual operations. |
| Malformed JSON and unsupported method | Bounded raw local stdin checks verified valid JSON-RPC output, a generic SDK error notification, an unsupported-method error and session recovery. |
| Invalid UTF-8 and oversized frame | Real local subprocess rejected each input, emitted a constant stderr message, closed the session and returned no JSON-RPC content for the rejected frame. |
| Reused request ID | Local framing regression prevents a repeated ID from entering the SDK session. Up to 4,096 request IDs are accepted before a reconnect is required. |
| Unknown tool and invalid arguments | Real SDK subprocess delivered generic errors without returning caller input, then serviced normal calls. |
| Cancellation and teardown | Official client cancellation reached the fake provider. A later call succeeded. Stdio coverage closed subprocesses normally. |
| Remote authorization, Host, Origin, CORS and SSE | Not applicable to the installed CLI. The CLI supports stdio only. |
| Server-initiated sampling, elicitation and dynamic registration | No application calls or capabilities for these features are implemented. |

The adapter reads no more than 65,537 bytes to decide whether a frame is
valid and requests a reconnect after a rejected frame or exhausted session.
The adapter preserves official SDK JSON-RPC handling. It wraps the pinned
FastMCP low-level server interface, so changes to the SDK pin require testing
the actual transport. CLI logging drops raw SDK diagnostics that can contain
caller data. SDK clients still receive protocol-generated generic errors.
The client remains responsible for its process budget, display sanitization,
and handling untrusted upstream text.

[Official MCP transports](https://modelcontextprotocol.io/specification/2025-11-25/basic/transports) ·
[Python SDK](https://github.com/modelcontextprotocol/python-sdk)
