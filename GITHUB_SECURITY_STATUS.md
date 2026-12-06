# GitHub security status

Target [amine-creator103/GeoMagData-MCP](https://github.com/amine-creator103/GeoMagData-MCP).
On 2026-12-06, GitHub CLI authenticated as `amine-creator103`. Exact repository
lookup returned `Could not resolve to a Repository`. The local branch is
`main`, with an unborn HEAD and no configured Git author. Before and after
states are unavailable for repository controls. The publishing gate has made
no remote mutations.

| Control | Status | Repository-specific read-back and fallback after publication |
| --- | --- | --- |
| Dependency graph | BLOCKED | Confirm under **Settings → Code security and analysis → Dependency graph**. Verify the Python dependency graph, including uv support. |
| Dependabot alerts | BLOCKED | Enable with the documented repository vulnerability-alerts endpoint and read it back. UI is in **Code security and analysis → Dependabot alerts**. |
| Dependabot security updates | BLOCKED | Enable automated security fixes and verify settings. The version-update file for uv and GitHub Actions is **CONFIGURED_PENDING**. |
| Dependency review | CONFIGURED_PENDING | Pinned public-repository PR workflow is staged. Verify on the first eligible PR and compare the check name. |
| Secret scanning and push protection | BLOCKED | Read repository `security_and_analysis` and verify scanning and push protection. Use **Code security and analysis → Secret scanning** if the API lacks the relevant fields. |
| Generic pattern scanning and validity checks | BLOCKED | Inspect eligibility and the actual free controls under **Secret scanning**. Enable the supported subset with read-back. |
| Private vulnerability reporting | BLOCKED | Enable with the repository `private-vulnerability-reporting` endpoint and verify through GET and the Security tab. |
| CodeQL default setup | BLOCKED | Configure Python through `repos/{owner}/{repo}/code-scanning/default-setup`, read it back, then verify the first analysis. Bandit ran locally. |
| Actions permissions | BLOCKED | Read repository Actions permissions and workflow permissions. Apply read-only default `GITHUB_TOKEN` and disable Actions approval or creation of pull requests unless an existing required workflow needs it. Use **Settings → Actions → General** if needed. |
| Branch protection and rulesets | BLOCKED | Read main branch protection and rulesets after initial publication. Require PRs and observed successful core and package checks by their actual job names, block force pushes and deletions, and preserve stronger existing controls. Avoid external reviewers or owner lockout. |
| Optional paid features, signing, merge queue and publication attestations | NOT_APPLICABLE | No paid product, release, or signing identity was requested. Reassess owner prerequisites before any restrictive change. |

GitHub documents free public-repository eligibility for relevant controls.
Eligibility alone does not show that a particular setting is effective.
The [Security tab](https://github.com/amine-creator103/GeoMagData-MCP/security)
and [Actions tab](https://github.com/amine-creator103/GeoMagData-MCP/actions)
are prospective target URLs. There is no published SHA, PR or run URL for
this audit.

[GitHub security quickstart](https://docs.github.com/en/code-security/getting-started/quickstart-for-securing-your-repository) ·
[Repositories REST API](https://docs.github.com/en/rest/repos/repos) ·
[Actions permissions API](https://docs.github.com/en/rest/actions/permissions) ·
[Branch protection API](https://docs.github.com/en/rest/branches/branch-protection)
