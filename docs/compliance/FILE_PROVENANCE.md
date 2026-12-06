# File provenance

The audited baseline was the initial Git index for this dedicated project.
The index held 57 project paths and the branch had no commit or remote.
Source review compared manifests, packaged contents, the public interfaces
used, code and fixture structure, and notices. No imported source tree,
binary, icon, third-party asset or bulk observation file was present.

| Paths | Origin and scope | Rights and evidence |
| --- | --- | --- |
| `src/**`, `tests/**`, `examples/**`, `scripts/**` | AI-assisted first-party implementation and synthetic regression cases from this project. Audit changed transport, numeric and build paths. | MIT for project-controlled content. Copyright title for each generated line is not asserted. No third-party snippets were identified during local review. |
| `README.md`, `docs/**`, root policies, `NOTICE`, `CITATION.cff` | Project-authored documentation and factual audit evidence. Official sources are linked. | MIT project material. Source providers retain rights and attribution in their own material and data. |
| `.github/**`, `.gitignore`, `.env.example`, `mkdocs.yml`, `pyproject.toml`, `REUSE.toml` | First-party project configuration with documented upstream tool references. | MIT. Actions fetched by SHA are separate distributions. |
| `LICENSE`, `LICENSES/MIT.txt` | Standard MIT legal text with the project's existing collective notice in LICENSE. The REUSE text came from REUSE's SPDX retrieval. | Preserve the applicable notices in redistributed project material. |
| `uv.lock`, `sbom/**` | Tool-generated factual package versions, names and dependency records. SBOM includes original package URLs and license metadata. | Origin mapped in REUSE. Package metadata references do not relicense dependencies. |
| Generated wheel and sdist | Built from the inspected tree using Hatchling. Wheel contains first-party code and notices. | MIT license metadata. Package hashes and content checks in test evidence. |
| Instruction XML, local environments and build output | Local-only project instructions and task evidence. | Outside the publication index. |

No independent ownership registry, provenance attestation for model training
data, or legal opinion was available. The review covers the files and session
history that were available locally. The sign-off scope is the original,
authorized project distribution described above. No copyrighted third-party
dependency or raw upstream dataset is bundled.
