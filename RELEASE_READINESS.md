# Release readiness

**READY_WITH_DOCUMENTED_LIMITATIONS** for the audited local stdio source and
package scope. The initial audited commit was published to the public
repository on `main`. GitHub settings and hosted results are recorded
in the GitHub security status report.

| Gate | Status |
| --- | --- |
| Original software scope, project terms and distribution notices | MIT and SPDX/REUSE verified. Copyright provenance and limits documented. |
| WDC data and attribution | Bounded scientific access verified. Project packages contain synthetic fixtures only. Commercial and downstream uses require source-specific review. |
| Runtime and protocol | Tested fixed-origin WDC transfer and bounded local SDK stdio. Prompts, resources, cancellation and malformed input handling verified. |
| Science | Verified against independent numerical and live CSV references in the documented scope. |
| Dependency and code security | Local advisory queries and SAST completed. Runtime SBOM and local secret checks recorded. |
| Packaging and tests | Verified build and clean-install evidence in the test report. |
| GitHub settings and Actions | Public `main` verified. CI and the hosted audit passed on the initial audited commit. |

[Audit report](AUDIT_REPORT.md) · [Test report](TEST_REPORT.md) ·
[GitHub security status](GITHUB_SECURITY_STATUS.md)

The application ships local stdio only. The independent audit evidence was gathered on Linux. Hosted CI also
executed the Windows and macOS matrix entries successfully. Source publication, package registry listing
and hosting are separate operations. MIT, provenance review, and automated
checks apply within their documented scope. Copyright title, vulnerability
absence, certification and sponsorship or subscription eligibility remain
outside those checks.
