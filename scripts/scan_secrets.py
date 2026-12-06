"""Scan Git's staged snapshot for common secret shapes without printing values."""

import re
import shutil
import subprocess
from pathlib import PurePosixPath

PATTERNS = {
    "private key": rb"-----BEGIN (?:[A-Z0-9]+ )?PRIVATE KEY-----",
    "GitHub token": rb"\b(?:gh[pousr]_[a-zA-Z0-9]{30,}|github_pat_[a-zA-Z0-9_]{40,})\b",
    "AWS access key": rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "API token": rb"\b(?:sk-(?:proj-)?[A-Za-z0-9_-]{32,}|xox[baprs]-[A-Za-z0-9-]{15,})\b",
    "URL password": rb"https?://[^/\s:@]+:[^/\s@]{6,}@",
    "credential assignment": rb"""(?im)^\s*(?:export\s+)?(?:api[_-]?key|access[_-]?token|password|secret)\s*=\s*["'][A-Za-z0-9_./+-]{12,}["']""",
}
DENIED_NAMES = {".env", ".netrc", "credentials", "GeoMagData_MCP_Codex_Master_Prompt.xml"}
DENIED_SUFFIX = {".key", ".pem", ".sqlite", ".pyc", ".log", ".xml"}
DENIED_DIRS = {".venv", ".agents", ".codex", ".aws", "dist", "site", "build", "__pycache__"}


def main() -> int:
    git = shutil.which("git")
    if git is None:
        raise SystemExit("Git is required to inspect the index.")
    files = subprocess.check_output([git, "ls-files", "-z"]).split(b"\0")  # noqa: S603
    problems = []
    for raw in filter(None, files):
        path = raw.decode("utf-8")
        parts = PurePosixPath(path)
        if (
            parts.name in DENIED_NAMES
            or parts.suffix in DENIED_SUFFIX
            or DENIED_DIRS.intersection(parts.parts)
            or (parts.name.startswith(".env.") and parts.name != ".env.example")
        ):
            problems.append((path, "excluded file"))
            continue
        # The index supplies the path. The colon form is a Git object selector.
        staged = subprocess.check_output([git, "show", f":{path}", "--"])  # noqa: S603
        for label, pattern in PATTERNS.items():
            if re.search(pattern, staged):
                problems.append((path, label))
    for path, label in problems:
        print(f"{path} — {label}")
    print(f"Scanned {len(files) - 1} staged paths. Findings: {len(problems)}.")
    return int(bool(problems))


if __name__ == "__main__":
    raise SystemExit(main())
