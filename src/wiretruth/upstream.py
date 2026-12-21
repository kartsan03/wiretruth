"""Compare results/upstream.json with the linked GitHub items and the committed results.

Read-only: it prints what a person should check and never edits a file. A closed issue or a merged
pull request is not proof of a fix. Only a tested release whose cells pass leads to a ``released``
proposal, and the version for ``fixed_in`` still has to be looked up.
"""

import json
import os
import re
from collections.abc import Callable, Mapping, Sequence
from http.client import HTTPException
from pathlib import Path
from typing import cast
from urllib.request import Request, urlopen

from wiretruth.formats import JsonObject, load_document
from wiretruth.results import SavedResults, load_results_grades
from wiretruth.site.build import _version_key

ITEM = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/(?:issues|pull)/(\d+)")
UNRESOLVED = ("reported", "confirmed", "fix-merged")

Fetch = Callable[[str], JsonObject]


def fetch(url: str) -> JsonObject:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "wiretruth"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return cast(JsonObject, json.load(response))


def short_name(url: str) -> str:
    match = ITEM.fullmatch(url)
    if match is None:
        raise ValueError(f"not a GitHub issue or pull request: {url}")
    return f"{match[1]}#{match[2]}"


def item_state(url: str, get: Fetch) -> str:
    """Return ``open``, ``merged``, ``closed`` (a pull request) or ``closed as <reason>``."""
    repo, number = short_name(url).split("#")
    document = get(f"https://api.github.com/repos/{repo}/issues/{number}")
    pull = document.get("pull_request")
    if isinstance(pull, dict):
        return "merged" if pull.get("merged_at") else cast(str, document["state"])
    if document["state"] == "open":
        return "open"
    return f"closed as {cast(str, document.get('state_reason') or 'completed').replace('_', ' ')}"


def cells(entry: JsonObject) -> set[tuple[str, str]]:
    return {
        (scenario, provider)
        for scenario in cast(list[str], entry["scenarios"])
        for provider in cast(list[str], entry["providers"])
    }


def failing(entry: JsonObject, saved: SavedResults) -> list[str]:
    """Describe the entry's cells that don't pass in one results file."""
    return [
        f"`{scenario}` over `{provider}` {saved.grades[scenario, provider].grade}"
        for scenario, provider in sorted(cells(entry) & saved.grades.keys())
        if saved.grades[scenario, provider].grade != "PASS"
    ]


def passing_since(
    entry: JsonObject, history: Sequence[SavedResults]
) -> tuple[SavedResults, SavedResults | None] | None:
    """Return the first tested release of the current all-pass streak and the one before it."""
    first = before = None
    for saved in reversed(history):
        if failing(entry, saved) or not cells(entry) & saved.grades.keys():
            before = saved
            break
        first = saved
    return (first, before) if first else None


def assess(
    entry: JsonObject, history: Sequence[SavedResults], states: Mapping[str, str], covered: bool
) -> str | None:
    """Return what to check for one entry, or None.

    ``covered`` means that another entry explains the cells. A ``released`` fix can leave a cell
    LOSSY, so only WRONG, CRASH and HANG count against it.
    """
    latest, status = history[-1], cast(str, entry["status"])
    red = failing(entry, latest)
    if status == "released":
        red = [cell for cell in red if not cell.endswith(" LOSSY")]
        if red and not covered:
            return f"`released`, but still failing in {latest.version}: {'; '.join(red)}"
        return None
    since = passing_since(entry, history)
    if since:
        first, before = since
        change = f" ({'; '.join(failing(entry, before))} in {before.version})" if before else ""
        return (
            f"every cell passes since {first.version}{change}. Rule out a changed scenario or "
            "shim, find the release with the fix, then set `released` and `fixed_in`"
        )
    facts = [
        f"{short_name(url)} is {states[url]}"
        for url in (entry["issue"], entry["pr"])
        if isinstance(url, str) and url in states and states[url] != "open"
    ]
    if not facts or (status == "fix-merged" and "merged" in facts[-1]):
        return None
    return (
        f"{' and '.join(facts)}, but {latest.version} still fails: {'; '.join(red)}. "
        "This doesn't prove a fix: read why, and don't set `fixed_in`"
    )


def report(root: Path, get: Fetch) -> tuple[str, bool]:
    """Return the Markdown report and whether every linked item was read."""
    entries = cast(list[JsonObject], load_document("upstream", root / "results/upstream.json"))
    history = {
        library: sorted(
            (load_results_grades(path) for path in (root / "results" / library).glob("*.json")),
            key=lambda saved: _version_key(saved.version),
        )
        for library in {cast(str, entry["library"]) for entry in entries}
    }
    states: dict[str, str] = {}
    unread: dict[str, str] = {}
    open_entries = [entry for entry in entries if entry["status"] in UNRESOLVED]
    for entry in open_entries:
        for url in (entry["issue"], entry["pr"]):
            if not isinstance(url, str) or url in states or url in unread:
                continue
            try:
                states[url] = item_state(url, get)
            except (OSError, HTTPException, KeyError, ValueError) as error:
                unread[url] = str(error)
    checks, unchanged = [], []
    for entry in entries:
        if entry["status"] not in (*UNRESOLVED, "released"):
            continue
        library = cast(str, entry["library"])
        explained: set[tuple[str, str]] = set()
        for other in entries:
            if other["library"] == library and other["status"] != "released":
                explained |= cells(other)
        covered = cells(entry) <= explained
        name = f"{library}, {short_name(cast(str, entry['issue'] or entry['pr']))}"
        finding = assess(entry, history[library], states, covered)
        if finding:
            checks.append(f"- {name}: {finding}.")
        elif entry["status"] in UNRESOLVED:
            unchanged.append(f"- {name}: `{entry['status']}`")
    sections = {
        "To check": checks or ["none"],
        "Unresolved, nothing new": unchanged or ["none"],
        "Not read": [f"- {short_name(url)}: {error}" for url, error in unread.items()],
    }
    lines = ["# Upstream reports"]
    for heading, items in sections.items():
        if items:
            lines.extend(["", f"## {heading}", "", *items])
    return "\n".join(lines) + "\n", not unread


def main() -> int:
    text, complete = report(Path.cwd(), fetch)
    print(text, end="")
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        with Path(summary).open("a") as stream:
            stream.write(text)
    return 0 if complete else 1


if __name__ == "__main__":
    raise SystemExit(main())
