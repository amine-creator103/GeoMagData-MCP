"""Check the sdist and wheel allowlists and required release metadata."""

from email.parser import BytesParser
from pathlib import Path, PurePosixPath
from tarfile import open as open_tar
from zipfile import ZipFile

SDIST_DIRS = {"src", "docs", "tests", "examples", "scripts", "LICENSES", "sbom"}
SDIST_FILES = {
    ".gitignore",
    "CITATION.cff",
    "COPYRIGHT.md",
    "DATA_LICENSES.md",
    "LICENSE_AUDIT.md",
    "NOTICE",
    "REUSE.toml",
    "THIRD_PARTY_LICENSES.md",
    "TRADEMARKS.md",
    "pyproject.toml",
    "uv.lock",
    "README.md",
    "LICENSE",
    "CHANGELOG.md",
    "mkdocs.yml",
    "PKG-INFO",
}
DIST = Path("dist")


def check_paths(paths: list[str]) -> None:
    for name in paths:
        path = PurePosixPath(name)
        if (
            path.is_absolute()
            or ".." in path.parts
            or any(part.startswith((".env", ".venv")) for part in path.parts)
            or path.suffix in {".xml", ".pem", ".key", ".log", ".pyc"}
        ):
            raise ValueError(f"Unexpected artifact member: {name}")


def main() -> None:
    (sdist,) = DIST.glob("geomagdata_mcp-*.tar.gz")
    (wheel,) = DIST.glob("geomagdata_mcp-*.whl")
    with open_tar(sdist, mode="r:gz") as archive:
        members = [item for item in archive.getmembers() if not item.isdir()]
        if any(not member.isfile() for member in members):
            raise ValueError("The source archive contains a non-file member.")
        check_paths([item.name for item in members])
        names = {PurePosixPath(item.name).parts[1] for item in members}
        if not SDIST_FILES <= names or names - SDIST_FILES - SDIST_DIRS:
            raise ValueError(f"Unexpected or missing sdist roots: {sorted(names)}")
    with ZipFile(wheel) as archive:
        names = archive.namelist()
        check_paths(names)
        if any(
            not (n.startswith("geomagdata_mcp/") or n.startswith("geomagdata_mcp-0.1.0.dist-info/"))
            for n in names
        ):
            raise ValueError("Unexpected wheel member.")
        (metadata_path,) = (n for n in names if n.endswith(".dist-info/METADATA"))
        meta = BytesParser().parsebytes(archive.read(metadata_path))
        if (
            meta["Name"] != "geomagdata-mcp"
            or meta["Version"] != "0.1.0"
            or meta["License-Expression"] != "MIT"
            or "spectrum" not in meta.get_all("Provides-Extra", [])
        ):
            raise ValueError("Wheel metadata does not match the release contract.")
        (entry_point,) = (n for n in names if n.endswith(".dist-info/entry_points.txt"))
        if b"geomagdata-mcp = geomagdata_mcp.cli:main" not in archive.read(entry_point):
            raise ValueError("Missing wheel console entry point.")
        if not all(
            any(n.endswith(f"/licenses/{notice}") for n in names)
            for notice in ("LICENSE", "NOTICE")
        ):
            raise ValueError("Missing wheel licensing material.")
    print(f"Verified {len(members)} sdist files and {len(names)} wheel files.")


if __name__ == "__main__":
    main()
