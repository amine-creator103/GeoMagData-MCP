# Threat model

Scope is the installed local stdio program, its fixed HTTPS downstream
service, and the source and package pipeline. The maintainer account
`amine-creator103` owns operational decisions about project configuration.
Assets include query privacy, scientific integrity, the process's CPU and
memory, the source tree, provenance and repository credentials.

```text
client process -> bounded UTF-8 stdio -> MCP SDK -> allowlisted tools
    -> validated domain query -> fixed WDC HTTPS origin
    -> bounded response and schema validation -> normalized observations
    -> analysis/preview -> SDK structured result -> client process
```

The client launching the subprocess and any downstream software that renders
or interprets its outputs operate at separate trust boundaries. GitHub and
PyPI are development and delivery boundaries.

| STRIDE | Boundary and misuse | Control and verification | Residual risk |
| --- | --- | --- | --- |
| Spoofing | User changes remote destination, upstream redirects to another origin | Fixed TLS origin, no environment proxy, route allowlist, encoded parameters, localhost redirect regression | Certificate authority, DNS, provider integrity and the local OS remain trusted |
| Tampering | Ambiguous or oversized provider payload changes scientific interpretation | Duplicate JSON keys rejected, strict UTF-8, identity encoding, type and body caps, HAPI status/shape verification, no partial analysis | Plausible but incorrect source measurements require scientific review |
| Repudiation | User disputes which data or processing were used | Exact bounded query, recorded sample count, source URL, citations, method parameters and deterministic normalized digest | No cryptographic provider signature or authenticated user audit log |
| Information disclosure | SDK validation logs repeat caller arguments, projected metadata exposes unrelated fields, artifacts contain local paths | CLI logs restricted to constant project messages, tool errors sanitized, station data narrowly projected, index and artifact scans | The requesting host can retain arguments and results. Upstream receives the query as HTTPS request parameters |
| Denial of service | Slow or hostile host/provider, duplicate IDs, oversized input, response bombs, prolonged cooldown | 64 KiB input frames and 4,096 unique request IDs per session, 4 MiB upstream bodies, rejection of compressed bodies, two upstream slots, four tool calls, deadlines, bounded cache and Retry-After; local protocol and mock-provider tests | A hostile local process can consume its own OS/session budget. Host timeouts and process limits complement application limits |
| Elevation of privilege | Untrusted metadata instructs an agent or arbitrary URL/file access bypasses tool restrictions | Allowlisted tools and origin, structured untrusted data, no shell or data-file capabilities, no public listener, and plain local resources | MCP annotations and prompts do not constrain downstream agent behavior |
| Tampering and disclosure | Compromised dependency, workflow or leaked staged secret | Locked registry hashes, verified tool downloads, read-only workflow permissions, SHA-pinned actions, separate scans, license checks and artifact verification | Dependency metadata, signed HTTPS infrastructure and the hosted runner remain external trust components |

The audit applied STRIDE categorization and used secure development guidance
as a reference. [OWASP API Security](https://owasp.org/API-Security/) ·
[NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final)
