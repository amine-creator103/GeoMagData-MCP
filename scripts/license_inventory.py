"""Summarize installed distribution license metadata without local paths or license text."""

from importlib.metadata import distributions
from pathlib import PurePath


def license_files(filename: PurePath) -> bool:
    return ".dist-info/licenses/" in filename.as_posix() or filename.name.upper().startswith(
        ("LICENSE", "LICENCE", "COPYING", "NOTICE")
    )


def main() -> None:
    print("# Linux dependency license inventory\n")
    print("Installed metadata from the full Python 3.12 Linux x86_64 locked environment.")
    print("License classifiers are identified as declarations where SPDX metadata is absent.")
    print("Count shows license and notice file entries in the installed distribution metadata.\n")
    print("| Distribution | Version | Declared licensing | License/notice entries |")
    print("| --- | --- | --- | ---: |")
    for dist in sorted(distributions(), key=lambda item: item.metadata["Name"].casefold()):
        name = dist.metadata["Name"]
        if name == "geomagdata-mcp":
            continue
        expression = dist.metadata.get("License-Expression")
        declared = [
            line.rsplit(" :: ", 1)[-1]
            for line in dist.metadata.get_all("Classifier", [])
            if line.startswith("License :: ")
        ]
        if not expression:
            license_field = dist.metadata.get("License", "").strip()
            if license_field.lower() in {"", "unknown"} or len(license_field) > 100:
                license_field = ""
            expression = license_field or ", ".join(declared) or "UNKNOWN"
        count = sum(license_files(file) for file in dist.files or ())
        source = f"https://pypi.org/project/{name}/{dist.version}/"
        print(f"| [{name}]({source}) | {dist.version} | {expression.replace('|', '/')} | {count} |")


if __name__ == "__main__":
    main()
