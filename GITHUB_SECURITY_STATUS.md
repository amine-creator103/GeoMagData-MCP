# GitHub security status

[GeoMagData-MCP](https://github.com/amine-creator103/GeoMagData-MCP) is public.
The default branch is `main`. GitHub and `git ls-remote` independently
reported the initial audited release commit as
`010a4a8835ce366855fdaac1806507310933c122`. GitHub recognized the
[MIT license](https://github.com/amine-creator103/GeoMagData-MCP/blob/main/LICENSE).

| Control | Publication status and read-back |
| --- | --- |
| Dependency graph | **Enabled and verified.** GitHub exported an SBOM with 112 package records. The hosted uv graph update succeeded. |
| Dependabot alerts and security updates | **Enabled and verified.** The alerts status endpoint returned HTTP 204 and automated security fixes reported `enabled: true`, `paused: false`. |
| Dependabot version updates | The uv and GitHub Actions configuration is published and GitHub scheduled both ecosystems. |
| Dependency review | A SHA-pinned workflow is configured for pull requests. It is outside the push event checks. |
| Secret scanning and push protection | **Enabled and verified.** Both statuses read back as `enabled`. |
| Generic secret patterns and partner validity checks | GitHub read-back remained `disabled`. The documented eligibility for those extra controls requires organization or enterprise Secret Protection. |
| Private vulnerability reporting | **Enabled and verified.** The reporting status endpoint returned `enabled: true`. |
| CodeQL | Default setup for Python completed with zero results on the initial commit. A configuration update requested Actions workflow analysis as well. |
| Actions permissions | **Verified.** The default workflow token is read-only, workflow PR approval is disabled, and full-length action SHA pinning is required. |
| Main branch protection | The release policy calls for pull requests, observed successful CI checks, and blocked force pushes and deletions. The live branch settings are the source of truth for enforcement. |

Publication checks on the initial audited commit:

- [CI](https://github.com/amine-creator103/GeoMagData-MCP/actions/runs/47701254704) succeeded across Linux, Windows and macOS and verified packaging.
- [License and dependency audit](https://github.com/amine-creator103/GeoMagData-MCP/actions/runs/47701254756) succeeded.
- [Dependency graph update](https://github.com/amine-creator103/GeoMagData-MCP/actions/runs/47701277013) succeeded for uv.
- [CodeQL Python analysis](https://github.com/amine-creator103/GeoMagData-MCP/actions/runs/47701298314) succeeded with zero results. The [configuration update for Python and Actions](https://github.com/amine-creator103/GeoMagData-MCP/actions/runs/47701529367) runs separately.

[Repository security](https://github.com/amine-creator103/GeoMagData-MCP/security) ·
[GitHub Actions](https://github.com/amine-creator103/GeoMagData-MCP/actions) ·
[GitHub security feature eligibility](https://docs.github.com/en/code-security/getting-started/github-security-features)
