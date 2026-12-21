"""Compare results/upstream.json with the linked GitHub items and the committed results.

Read-only: it prints what a person should check and never edits a file. A closed issue or a merged
pull request is not proof of a fix. Only a tested release whose cells pass leads to a ``released``
proposal, and the version for ``fixed_in`` still has to be looked up.
"""

import json
import os
import re
from collections.abc import Callable, Mapping, Sequence
from collections.abc import Set as AbstractSet
from http.client import HTTPException
from pathlib import Path
from typing import cast
from urllib.request import Request, urlopen

from wiretruth.formats import JsonObject, load_document
from wiretruth.results import SavedResults, load_results_grades
from wiretruth.site.build import _version_key

ITEM = re.compile(r"https://github\.com/([\w.-]+/[\w.-]+)/(?:issues|pull)/(\d+)(?:[/?#].*)?")
UNRESOLVED = ("reported", "confirmed", "fix-merged", "disputed")
RED = ("WRONG", "CRASH", "HANG")

Cell = tuple[str, str]
Fetch = Callable[[str], JsonObject]


def fetch(url: str) -> JsonObject:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "wiretruth"}
    if token := os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(url, headers=headers), timeout=30) as response:
        return cast(JsonObject, json.load(response))


def short_name(url: str) -> str:
    """Return ``owner/repo#number``, or the URL itself if it isn't a GitHub item."""
    match = ITEM.fullmatch(url)
    return f"{match[1]}#{match[2]}" if match else url


def item_state(url: str, get: Fetch) -> str:
    """Return ``open``, ``merged``, ``closed`` (a pull request) or ``closed as <reason>``."""
    match = ITEM.fullmatch(url)
    if match is None:
        raise ValueError("not a GitHub issue or pull request")
    document = get(f"https://api.github.com/repos/{match[1]}/issues/{match[2]}")
    pull = document.get("pull_request")
    if isinstance(pull, dict):
        return "merged" if pull.get("merged_at") else cast(str, document["state"])
    if document["state"] == "open":
        return "open"
    return f"closed as {cast(str, document.get('state_reason') or 'completed').replace('_', ' ')}"


def cells(entry: JsonObject) -> set[Cell]:
    return {
        (scenario, provider)
        for scenario in cast(list[str], entry["scenarios"])
        for provider in cast(list[str], entry["providers"])
    }


def not_passing(entry: JsonObject, saved: SavedResults) -> dict[Cell, str]:
    """Return the grade of each of the entry's cells that doesn't pass in one results file.

    A cell the file doesn't have counts as ``missing``: nothing shows that it passes.
    """
    grades = {
        cell: saved.grades[cell].grade if cell in saved.grades else "missing"
        for cell in sorted(cells(entry))
    }
    return {cell: grade for cell, grade in grades.items() if grade != "PASS"}


def describe(grades: Mapping[Cell, str]) -> str:
    return "; ".join(
        f"`{scenario}` over `{provider}` {grade}" for (scenario, provider), grade in grades.items()
    )


def passing_since(
    entry: JsonObject, history: Sequence[SavedResults]
) -> tuple[SavedResults, SavedResults | None] | None:
    """Return the first tested release of the current all-pass streak and the one before it."""
    first = before = None
    for saved in reversed(history):
        if not_passing(entry, saved):
            before = saved
            break
        first = saved
    return (first, before) if first else None


def assess(
    entry: JsonObject,
    history: Sequence[SavedResults],
    states: Mapping[str, str],
    explained: AbstractSet[Cell] = frozenset(),
) -> str | None:
    """Return what to check for one entry, or None.

    ``explained`` holds the cells that another entry accounts for. A ``released`` fix can leave a
    cell LOSSY, so only WRONG, CRASH and HANG count against it.
    """
    latest, status = history[-1], cast(str, entry["status"])
    grades = not_passing(entry, latest)
    if status == "released":
        red = {cell: g for cell, g in grades.items() if g in RED and cell not in explained}
        return (
            f"`released`, but still failing in {latest.version}: {describe(red)}" if red else None
        )
    since = passing_since(entry, history)
    if since:
        first, before = since
        change = f" ({describe(not_passing(entry, before))} in {before.version})" if before else ""
        return (
            f"every cell passes since {first.version}{change}. Rule out a changed scenario or "
            "shim, find the release with the fix, then set `released` and `fixed_in`"
        )
    facts = [
        f"{short_name(url)} is {states[url]}"
        for url in (entry["issue"], entry["pr"])
        if isinstance(url, str) and url in states and states[url] != "open"
    ]
    if not facts:
        return None
    if status == "fix-merged" and states.get(cast(str, entry["pr"])) == "merged":
        advice = (
            "Check whether that release has the fix. If it does, set `released` and `fixed_in`, "
            "and track what still fails"
        )
    else:
        advice = "This doesn't prove a fix: read why, and don't set `fixed_in`"
    return (
        f"{' and '.join(facts)}, but not every cell passes in {latest.version}: "
        f"{describe(grades)}. {advice}"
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
        explained: set[Cell] = set()
        for other in entries:
            if other["library"] == library and other["status"] != "released":
                explained |= cells(other)
        name = f"{library}, {short_name(cast(str, entry['issue'] or entry['pr'] or 'no link'))}"
        finding = assess(entry, history[library], states, explained)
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
