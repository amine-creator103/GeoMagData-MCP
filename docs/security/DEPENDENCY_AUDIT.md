# Dependency and build audit

The lock contains 108 registry packages from `https://pypi.org/simple`. The
otherwise separate local project entry is editable during development.
Windows and Python-version marker branches remain in the lock. Python 3.12
Linux x86_64 was used for advisory queries and actual distribution inspection.

- `pip-audit 2.10.1` queried advisories for all 108 registry version pins,
  including packages for other platforms. Exit 0, no known vulnerabilities.
  The requirements passed to the advisory query list versions. Artifact
  hashes and source URLs remain in the uv lock.
- The installed environment scan with `--local --skip-editable` also
  exited 0 with no known vulnerabilities. It excluded the editable first-party
  app and its scanner result reported that omission. Local SAST, review and
  tests cover that app.
- The runtime CycloneDX 1.6 SBOM at `sbom/linux-x86_64-py312-spectrum.cdx.json`
  represents the full Linux x86_64 Python 3.12 runtime closure, including the
  SciPy extra. CycloneDX 7.6.0 generated and schema-validated 31 library
  components and 32 dependency records. It excludes tool and development
  distributions and machine-local URLs. The uv lock records upstream archive
  hashes, while the SBOM identifies installed product components. An archive
  hash was not assigned to an installed component without an exact match.
- The [license inventory](../compliance/dependency-licenses.md) covers the
  installed development, build, audit, runtime and spectrum sets. It gives the
  distribution source and available notices. NumPy, SciPy and cryptography
  retain their own package and native-component notices. MPL-covered certifi
  and the REUSE/GPL and docutils development tooling are upstream
  distributions, separate from the product archives. The Linux inventory
  records zero notice entries for `python-debian` in the installed wheel as
  observed. The declared `GPL-2.0-or-later` package is an audit dependency.
- Hatchling is pinned to 1.33.0. The build dependency group explicitly locks
  Hatchling and its transitive inputs. CI builds in that locked environment
  with `python -m build --no-isolation`. The project has no custom build hook.
  Full commit pins in the workflows were matched to official action releases.
- Gitleaks 8.30.1 and actionlint 1.7.12 were fetched from official GitHub
  releases, with release-asset SHA-256 values verified before execution.
  The releases were installed in an isolated temporary directory.

To regenerate the Linux runtime SBOM, sync the locked 3.12 project with
`--no-default-groups --no-install-project --extra spectrum`, then run
`cyclonedx-py environment -E --pyproject pyproject.toml --output-reproducible --sv 1.6`
against that environment's Python executable. The distribution license table
uses `python scripts/license_inventory.py` with all dependency groups and
extras installed.

The project distributes source and a first-party wheel. No package signing,
release attestation, external registry, or SLSA level is claimed. Platform
inventory and artifact and test checks are recorded in the root test report.
[SBOM guidance](https://www.cisa.gov/sbom) · [CycloneDX 1.6](https://cyclonedx.org/docs/1.6/json/) ·
[SLSA](https://slsa.dev/)

Manual review opened installed notice texts for NumPy, SciPy, cryptography,
certifi, Hypothesis, pathspec, REUSE and docutils. The NumPy and SciPy
notices included separate native component statements, and docutils ships
mixed notices including BSD and GPL text. The Python Debian wheel declared
GPL in package metadata and carried in-source notices, with no separate
license/notice file indexed by the report. These source texts and build
tools remain in the upstream distributions.
