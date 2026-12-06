# Development ledger

| Phase | Evidence |
| --- | --- |
| 01 Discovery | Official documents, registry search and direct small HTTP probes in the [provider contract](api-contract.md) and [sources](sources.md). |
| 02 Architecture | Typed src layout, SDK lifespan, CLI, provider protocol, dependency lock and [design](architecture.md). |
| 03 Upstream | Fixed-origin TLS client, retry and rate/size controls, cache, status and schema checks. |
| 04 Domain | Metadata, integer-nanosecond time axis, named vectors, quality and provenance models. |
| 05 MCP tools | [Thirteen contracts](tools.md), including the SciPy-gated tool. |
| 06 Numerics | [Independent validation](scientific-validation.md), including analytical and standard-library comparisons. |
| 07 Protocol | Official stdio client, resources, prompts, error recovery, cancellation and [host examples](clients.md). |
| 08 Security | Static scanner, dependency advisory scan, staged secret scan and threat review in the root audit. |
| 09 Test and CI | Offline tests, explicit live mode, and a pinned-action CI workflow. See [execution evidence](test-evidence.md). |
| 10 Performance | [Seeded computation and transport measurements](performance.md), and upstream limit tests. |
| 11 Community | README, contribution and security policies, citation metadata, issue templates and docs site. |
| 12 Release gate | Fresh environment and distribution checks, audit, limitations and decision in the root release readiness report. |
| 13 Publication | GitHub account verified as `amine-creator103`; repository lookup returned absent. Publication requires the confirmed Git author and a verified commit. |

The command sandbox could not resolve network endpoints and timed out on
stdio subprocess initialization. Narrowly scoped external runs allowed
real TLS, dependency and MCP verification. Development used an isolated
virtual environment and the project-local Git repository.
