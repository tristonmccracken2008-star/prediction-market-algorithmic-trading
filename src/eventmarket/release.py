"""Release manifest: the deployed files must be exactly the files that were reviewed.

    python -m eventmarket.release build  FOLDER MANIFEST
    python -m eventmarket.release verify FOLDER MANIFEST

``verify`` is meant to run before a service starts. It exits with an error if any file is changed, missing or extra.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path


def build_manifest(folder: str | Path) -> dict[str, str]:
    folder = Path(folder)
    return {path.relative_to(folder).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(folder.rglob("*")) if path.is_file() and "__pycache__" not in path.parts}


def verify_manifest(folder: str | Path, expected: dict[str, str]) -> list[str]:
    actual = build_manifest(folder)
    return ([f"missing: {name}" for name in sorted(expected.keys() - actual.keys())]
            + [f"unexpected: {name}" for name in sorted(actual.keys() - expected.keys())]
            + [f"changed: {name}" for name in sorted(actual.keys() & expected.keys()) if actual[name] != expected[name]])


def main(arguments: list[str]) -> int:
    if len(arguments) != 3 or arguments[0] not in ("build", "verify"):
        print(__doc__)
        return 2
    command, folder, manifest = arguments
    if command == "build":
        Path(manifest).write_text(json.dumps(build_manifest(folder), indent=2) + "\n")
        return 0
    problems = verify_manifest(folder, json.loads(Path(manifest).read_text()))
    print("\n".join(problems) if problems else "release verified")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
