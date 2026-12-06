# Third-party software

The project distributes its own source and wheel. Python and CI tooling fetch
dependencies separately. Dependency distributions keep their own license
files and notices. The source and wheel include no vendored dependency code,
dependency binaries, provider logos or downloaded observation fixtures.

The [dependency license inventory](docs/compliance/dependency-licenses.md)
records installed metadata and available license files for the audited Linux
resolution, with links to the original distributions. The
[dependency audit](docs/security/DEPENDENCY_AUDIT.md) records scoped advisory
checks, the build toolchain and SBOM details.

The official MCP Python SDK and HAPI specification were consulted for
interoperability. GitHub Actions source and other tool releases remain in
their respective upstream projects.
