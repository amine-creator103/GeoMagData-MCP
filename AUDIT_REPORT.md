# Independent project audit

**Scope.** GeoMagData MCP 0.1.0, initial workspace and remediated source,
reviewed on 2026-12-06. The starting Git index contained 57 paths, with an
unborn `main`, no remote, and no separate project history. An isolated
checkout of the exact index built a wheel and sdist. The clean baseline
wheel passed 111 offline tests with one live case deselected in 12.22 s,
passed Ruff and mypy, and negotiated MCP `2025-11-25` with 13 tools.

## Findings and remediation

Severities reflect impact inside this local stdio threat boundary. No CVE
identifier or CVSS rating was assigned to a project finding.

| ID | Severity | Observed issue and impact | Remediation and verification |
| --- | --- | --- | --- |
| SEC-01 | Medium | SDK stdio consumed whole lines before request validation. Reused request IDs could replace SDK in-flight state. | Bounded binary-line adapter, strict UTF-8, bounded request ID ledger and rejection of reused IDs. Controlled subprocess and framing tests passed. A trusted local host still owns OS process limits. |
| SEC-02 | Medium | SDK exception diagnostics could include caller data. | CLI stderr accepts only project framing diagnostics with constant text. Validation and tool failures remain structured and omit caller arguments. Regressions use synthetic markers. |
| SEC-03 | Medium | Remote Retry-After could set an effectively permanent local throttle. A sleeper could hold the rate lock. | Maximum 900-second cooldown, bounded request deadline, sleeping outside the shared rate lock. Fake-provider tests verify media type rejection, retries, deadlines and slot recovery. |
| SEC-04 | Low | Export protected ASCII formula prefixes only. Python configuration could express invalid resource limits. | Add full-width prefix handling for text CSV cells and reject invalid startup settings. Unit regressions verify both. |
| SCI-01 | Medium | Scaling around zero distorted variation at high baselines. Baseline code computed standard deviation and MAD of approximately 1.110223 for the representable samples 10¹⁶ and 10¹⁶ + 2, where both are 1. | Center dispersion and spectral inputs, and compute quantiles and MAD relative to a representative offset. A regression demonstrates population standard deviation and MAD of 1 and sample standard deviation of √2. Live CSV remained in agreement. |
| COM-01 | Low | Project notices, file-level SPDX mappings, dependency provenance and specific usage terms were incomplete. | Checked MIT text and installed license metadata, added REUSE annotations, a validated SBOM, package NOTICE, and WDC data-rights scope. The project license grants only the rights the licensor can grant. |
| OPS-01 | Resolved for publication | Git author setup initially blocked the first commit. | The approved repository-local identity was configured and the public initial commit was verified. See the GitHub status report for hosted checks and controls. |

## Evidence

- [License audit](LICENSE_AUDIT.md), [file provenance](docs/compliance/FILE_PROVENANCE.md),
  [dependency licenses](docs/compliance/dependency-licenses.md), and [data usage](DATA_LICENSES.md)
- [STRIDE threat model](docs/security/THREAT_MODEL.md),
  [MCP conformance](docs/security/MCP_CONFORMANCE.md), and
  [dependency and build security](docs/security/DEPENDENCY_AUDIT.md)
- [Runtime SBOM](sbom/linux-x86_64-py312-spectrum.cdx.json),
  [scientific conclusions](docs/scientific-validation.md), and [test evidence](TEST_REPORT.md)
- [GitHub controls and blockers](GITHUB_SECURITY_STATUS.md)

## Privacy boundaries

The installed program collects no telemetry, prompts or credentials. It
sends validated station, dataset, parameter and time-range queries to the
Edinburgh WDC over TLS. Metadata may remain in memory for 15 minutes.
Observation payloads and exports remain in the request/client path, with
no runtime data-file writes. The host can retain output by its own policy.
CI retains ordinary job output. Secret scans report redacted findings and
no raw scan artifacts are published.

The reachability review found no staged credentials, upstream data fixtures,
or local-environment artifacts. The two local instruction XML files remain
Git-ignored. See the final test report for scan counts and exact scope.

## Phase disposition

| Phase | Evidence or blocker |
| --- | --- |
| 01 Baseline | Exact starting index rebuilt and tested in isolation. |
| 02 Copyright and licensing | MIT text, SPDX/REUSE, installed notices, provenance and distribution scope reviewed. |
| 03 WDC data rights | Usage and attribution rules verified; synthetic-only packaging and acknowledgement provenance checked. |
| 04 Threat model | STRIDE and runtime trust boundaries documented; configuration validation added. |
| 05 MCP | Official SDK subprocess and controlled framing, errors and cancellation tests. |
| 06 Network and resources | Bounded HTTP retry, MIME validation, limits, structured data and CSV safeguards verified. |
| 07 Secrets/privacy | Local signature and independent redacted scans with a separate synthetic control. |
| 08 Dependencies/build | All-platform lock pins and actual installed packages audited; CycloneDX runtime inventory validated. |
| 09 Science | Analytic and independent live CSV cases verified; dispersion defect corrected. |
| 10 Verification | Full regression, packaging and performance evidence in the test report. |
| 11 CI policy | Read-only, pinned CI, scheduled advisory and license checks, dependency review and Dependabot configured. Hosted CI and the audit workflow passed on the initial audited commit. |
| 12 GitHub settings | Published repository controls configured and checked. See the GitHub status report. |
| 13 Release gate | Scope, findings, local checks and release verdict documented. |
| 14 Publication | Published to the authorized public repository. The initial SHA and hosted results appear in the GitHub status report. |
