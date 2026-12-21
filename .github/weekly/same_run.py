"""Exit 0 if PENDING already has the pins, grades and statuses that the weekly run NEW changed on BASE.

    python3 -I .github/weekly/same_run.py BASE NEW PENDING

The arguments are git refs. Only package pins, grades and requirement statuses count, as in
``run --check-against``, so notes edited during review don't matter. Any difference, missing file or
unreadable document exits 1, and the job opens a new PR.
"""

import json
import subprocess
import sys


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def content(ref: str, path: str) -> object:
    document = json.loads(git("show", f"{ref}:{path}"))
    if path.startswith("results/"):
        return sorted(
            (
                cell["scenario"],
                cell["provider"],
                cell["grade"],
                sorted((item["id"], item["status"]) for item in cell["requirements"]),
            )
            for cell in document["cells"]
        )
    return document["packages"]


def main() -> int:
    base, new, pending = sys.argv[1:]
    paths = [
        path
        for path in git("diff", "--no-renames", "--name-only", base, new).splitlines()
        if path.startswith("results/") or path.endswith("/wiretruth-shim.json")
    ]
    try:
        same = bool(paths) and all(content(new, path) == content(pending, path) for path in paths)
    except (subprocess.CalledProcessError, ValueError, KeyError, TypeError):
        same = False
    return 0 if same else 1


if __name__ == "__main__":
    raise SystemExit(main())
