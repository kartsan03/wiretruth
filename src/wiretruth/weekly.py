"""Weekly release checks and an artifact for the separate PR-opening job."""

import argparse
import json
import os
import re
import subprocess
import sys
import textwrap
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from http.client import HTTPException
from pathlib import Path
from typing import Literal, cast
from urllib.parse import quote
from urllib.request import urlopen

from wiretruth import envs, formats, results
from wiretruth.formats import JsonObject, ShimManifest
from wiretruth.runner import GLYPHS

# Version limits for companion packages whose latest release the harness can't grade yet, such as
# {"google-genai": "<3"}.
HOLDS: Mapping[str, str] = {}
# A rendered grade change that ends in a pass, as written by grade_changes.
FIXED = re.compile(r"` (?:LOSSY|WRONG|CRASH|HANG) → PASS\b")
SOURCE_LINK = re.compile(
    r"https://github\.com/(?P<repo>[\w.-]+/[\w.-]+)/blob/(?P<ref>[\w.+-]+)/"
    r"(?P<path>[\w./@+-]*\w)(?P<query>\?[\w=&-]+)?(?:#(?P<anchor>[\w-]+))?"
)


@dataclass(frozen=True)
class PinCheck:
    status: Literal["matches", "differs", "error"]
    details: tuple[str, ...] = ()


@dataclass(frozen=True)
class Update:
    before: results.SavedResults
    after: results.SavedResults
    pins: tuple[str, ...]
    changes: tuple[str, ...]
    red: tuple[str, ...]
    stale_links: tuple[str, ...] = ()


def replace_pins(text: str, old: Mapping[str, str], new: Mapping[str, str]) -> str:
    for name, version in old.items():
        pin = f'"{name}": "{version}"'
        if text.count(pin) != 1:
            raise ValueError(f"expected exactly one occurrence of {pin}")
        text = text.replace(pin, f'"{name}": "{new[name]}"')
    return text


def heading_anchors(markdown: str) -> set[str]:
    """Return GitHub's anchors for the ``#`` headings of a Markdown file."""
    anchors: set[str] = set()
    counts: Counter[str] = Counter()
    text = re.sub(
        r"^ {0,3}(`{3,}|~{3,}).*?(?:^ {0,3}\1[`~]*[ \t]*$|\Z)", "", markdown, flags=re.M | re.S
    )
    for title in re.findall(r"^#{1,6}[ \t]+(.+?)[ \t]*$", text, re.MULTILINE):
        anchor = re.sub(r"[^\w\- ]", "", title.lower()).replace(" ", "-")
        anchors.add(f"{anchor}-{counts[anchor]}" if counts[anchor] else anchor)
        counts[anchor] += 1
    return anchors


def move_lines(anchor: str, old: str, new: str) -> str | None:
    """Return the line anchor of the same text in ``new``, if both files have it exactly once.

    With a second copy in ``old``, the one left in ``new`` might not be the linked one.
    """
    match = re.fullmatch(r"L(\d+)(?:-L(\d+))?", anchor)
    if match is None:
        return None
    first = int(match[1])
    size = int(match[2] or first) - first + 1
    block, lines = old.splitlines()[first - 1 : first - 1 + size], new.splitlines()
    if first < 1 or size < 1 or len(block) != size or not any(line.strip() for line in block):
        return None

    def starts(source: list[str]) -> list[int]:
        return [i + 1 for i in range(len(source) - size + 1) if source[i : i + size] == block]

    found = starts(lines)
    if len(found) != 1 or len(starts(old.splitlines())) != 1:
        return None
    return f"L{found[0]}" + (f"-L{found[0] + size - 1}" if match[2] else "")


def update_links(text: str, old: str, new: str) -> tuple[str, tuple[str, ...]]:
    """Point source links pinned to release ``old`` at ``new`` where the target still exists.

    A linked line range moves only with identical text. Every other link stays on the old
    release, where it's still correct, and is returned for review with the reason.
    """
    if old == new:
        return text, ()
    stale: dict[str, None] = {}
    sources: dict[str, str | None] = {}

    def source(repo: str, ref: str, path: str) -> str | None:
        url = f"https://raw.githubusercontent.com/{repo}/{ref}/{path}"
        if url not in sources:
            try:
                sources[url] = fetch_text(url)
            except (OSError, ValueError, HTTPException):
                sources[url] = None
        return sources[url]

    def replace(match: re.Match[str]) -> str:
        repo, ref, path, anchor = match.group("repo", "ref", "path", "anchor")
        if ref not in (old, f"v{old}"):
            return match[0]
        new_ref = ref.removesuffix(old) + new
        target = source(repo, new_ref, path)
        moved = anchor
        reason = f"can't read the file at {new_ref}" if target is None else None
        if target is not None and anchor is not None:
            if re.fullmatch(r"L\d+(-L\d+)?", anchor):
                before = source(repo, ref, path)
                moved = None if before is None else move_lines(anchor, before, target)
                reason = None if moved else f"the linked lines changed in {new_ref}"
            elif anchor not in heading_anchors(target):
                reason = f"no such heading at {new_ref}"
        if reason:
            stale[f"{match[0]} ({reason})"] = None
            return match[0]
        url = f"https://github.com/{repo}/blob/{new_ref}/{path}{match['query'] or ''}"
        return url + (f"#{moved}" if moved else "")

    return SOURCE_LINK.sub(replace, text), tuple(stale)


def normalize(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def select_extras(requirements: Sequence[str], companions: Sequence[str]) -> tuple[str, ...]:
    selected = []
    for companion in companions:
        candidates: list[str] = []
        for requirement in requirements:
            name = re.match(r"[A-Za-z0-9_.-]+", requirement)
            if name is None or normalize(name[0]) != normalize(companion):
                continue
            extras = re.findall(r"\bextra\s*==\s*['\"]([^'\"]+)['\"]", requirement)
            if not extras:
                candidates = []
                break
            candidates.extend(extras)
        if candidates:
            extra = companion if companion in candidates else candidates[0]
            if extra not in selected:
                selected.append(extra)
    return tuple(selected)


def python_requirements(
    manifest: ShimManifest, version: str, requires_dist: Sequence[str]
) -> tuple[str, ...]:
    primary = manifest.primary_package
    companions = sorted(name for name in manifest.packages if name != primary)
    extras = select_extras(requires_dist, companions)
    requirement = primary + (f"[{','.join(extras)}]" if extras else "") + f"=={version}"
    return (
        requirement + (f",{HOLDS[primary]}" if primary in HOLDS else ""),
        *(name + HOLDS.get(name, "") for name in companions),
    )


def parse_compile_output(output: str, packages: Mapping[str, str]) -> dict[str, str]:
    resolved = envs.parse_installed_packages(output)
    return {name: resolved[normalize(name)] for name in packages}


def matching_upstream(
    upstream: Sequence[JsonObject], library: str, cell: tuple[str, str]
) -> list[JsonObject]:
    scenario, provider = cell
    return [
        entry
        for entry in upstream
        if entry["library"] == library
        and scenario in cast(list[str], entry["scenarios"])
        and provider in cast(list[str], entry["providers"])
    ]


def grade_changes(
    before: results.SavedResults, after: results.SavedResults, upstream: Sequence[JsonObject]
) -> tuple[str, ...]:
    changes = []
    for cell in sorted(before.grades.keys() | after.grades.keys()):
        old, new = before.grades.get(cell), after.grades.get(cell)
        if old is not None and new is not None and old.grade == new.grade:
            continue
        scenario, provider = cell
        line = (
            f"`{scenario}` over `{provider}` "
            f"{old.grade if old else 'absent'} → {new.grade if new else 'absent'}"
        )
        issue = next(
            (
                entry["issue"]
                for entry in matching_upstream(upstream, after.name, cell)
                if entry["issue"]
            ),
            None,
        )
        if issue:
            line += f" ([upstream]({issue}))"
        changes.append(line)
    return tuple(changes)


def new_red_cells(after: results.SavedResults, upstream: Sequence[JsonObject]) -> tuple[str, ...]:
    return tuple(
        f"`{scenario}` over `{provider}`: {grade.grade}"
        for (scenario, provider), grade in sorted(after.grades.items())
        if grade.grade in {"WRONG", "CRASH", "HANG"}
        and not matching_upstream(upstream, after.name, (scenario, provider))
    )


def changelog_bullet(update: Update) -> str:
    saved = update.after
    counts = Counter(cell.grade for cell in saved.grades.values())
    parts = [f"{counts[grade]} {grade}" for grade in GLYPHS if counts[grade]]
    totals = ", ".join(parts[:-1]) + " and " + parts[-1] if len(parts) > 1 else "".join(parts)
    path = f"results/{saved.name}/{saved.version}.json"
    changes = (
        f"Grade changes from {update.before.version}: {'; '.join(update.changes)}."
        if update.changes
        else f"No grade changes from {update.before.version}."
    )
    return textwrap.fill(
        f"- {saved.name} {saved.version}: {totals} of {len(saved.grades)} cells "
        f"([{path}]({path})). {changes}",
        width=116,
        subsequent_indent="  ",
        break_long_words=False,
        break_on_hyphens=False,
    )


def insert_changelog(text: str, bullets: Sequence[str]) -> str:
    heading = re.search(r"^## \[Unreleased\][^\n]*\n", text, re.MULTILINE)
    if heading is None:
        raise ValueError("CHANGELOG.md has no Unreleased section")
    following = re.search(r"^## ", text[heading.end() :], re.MULTILINE)
    end = heading.end() + following.start() if following else len(text)
    section = text[heading.end() : end]
    results_heading = re.search(r"^### Results[ \t]*\n", section, re.MULTILINE)
    added = "\n".join(bullets) + "\n"
    if results_heading:
        index = results_heading.end()
        section = section[:index] + added + section[index:]
    else:
        section = section.rstrip("\n") + "\n\n### Results\n" + added + "\n"
    return text[: heading.end()] + section + text[end:]


def pr_body(
    updates: Sequence[Update],
    skipped: Sequence[str],
    checks: Mapping[str, PinCheck],
    up_to_date: Sequence[str],
    run_url: str | None,
) -> str:
    summary = "Weekly library release results"
    if run_url:
        summary += f" ([Actions run]({run_url}))"
    red = [f"- {update.after.name}: {cell}" for update in updates for cell in update.red]
    review = [
        f"- {update.after.name}: {change}"
        for update in updates
        for change in update.changes
        if not FIXED.search(change)
    ]
    review.extend(f"{cell}, no upstream report" for cell in red)
    review.extend(f"- {item}" for item in skipped)
    for name, check in checks.items():
        if check.status != "matches":
            review.append(f"- {name}: committed pins: {check.status}")
            review.extend(f"  - {line}" for line in check.details)
    review.extend(
        f"- {update.after.name}: link not updated: {link}"
        for update in updates
        for link in update.stale_links
    )
    if red:
        review.extend(
            [
                "",
                "The PR is labelled `blocked` until each cell has an entry in "
                "`results/upstream.json`.",
            ]
        )
    versions = {
        update.after.name: f"- {update.after.name}: {update.before.version} → "
        f"{update.after.version}; " + "; ".join(update.pins)
        for update in updates
    }
    sections = {
        "Needs review": review,
        "Fixed cells": [
            f"- {update.after.name}: {change}"
            for update in updates
            for change in update.changes
            if FIXED.search(change)
        ],
        "Upgrades with grade changes": [
            versions[update.after.name] for update in updates if update.changes
        ],
        "Upgrades without grade changes": [
            versions[update.after.name] for update in updates if not update.changes
        ],
        "Up to date": [f"- {name}" for name in up_to_date],
        "Package drift with the same grades": [
            f"- {name}: {line}"
            for name, check in checks.items()
            if check.status == "matches"
            for line in check.details
        ],
    }
    lines = [summary + "."]
    for heading, items in sections.items():
        if items or heading in {"Needs review", "Fixed cells"}:
            lines.extend(["", f"## {heading}", "", *(items or ["none"])])
    lines.extend(
        [
            "",
            "## Not updated by this job",
            "",
            "Prose in manifest notes, links in `shim.py`, the README's results links, "
            "`results/upstream.json` statuses and `docs/validation.md`.",
            "",
        ]
    )
    return "\n".join(lines)


def command(root: Path, *args: str, input: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=root, input=input, capture_output=True, text=True, check=False)


def failure(result: subprocess.CompletedProcess[str]) -> str:
    return " / ".join((result.stderr.strip() or result.stdout.strip()).splitlines()[-8:])


def checked(root: Path, *args: str) -> str:
    result = command(root, *args)
    if result.returncode:
        raise envs.RunError(f"{' '.join(args)} exited {result.returncode}: {failure(result)}")
    return result.stdout.strip()


def git(root: Path, *args: str) -> str:
    return checked(root, "git", *args)


def commit(root: Path, message: str, *paths: str) -> None:
    git(root, "add", "--", *paths)
    git(
        root,
        "-c",
        "user.name=github-actions[bot]",
        "-c",
        "user.email=41898273+github-actions[bot]@users.noreply.github.com",
        "commit",
        "--quiet",
        "--message",
        message,
    )


def build_env(root: Path, name: str) -> None:
    checked(root, sys.executable, "-m", "wiretruth", "envs", "--build", name)


def offline_run(root: Path, name: str, flag: str) -> subprocess.CompletedProcess[str]:
    return command(
        root,
        "unshare",
        "-rn",
        "sh",
        "-c",
        'ip link set lo up && exec "$@"',
        "sh",
        sys.executable,
        "-m",
        "wiretruth",
        "run",
        "--lib",
        name,
        flag,
    )


def check_pins(root: Path, name: str) -> PinCheck:
    try:
        build_env(root, name)
        run = offline_run(root, name, "--check-against")
    except (OSError, ValueError) as error:
        return PinCheck("error", tuple(str(error).splitlines()[-8:]))
    if run.returncode not in (0, 1):
        return PinCheck("error", tuple((run.stderr or run.stdout).splitlines()[-8:]))
    details = tuple(
        line
        for line in run.stdout.splitlines()
        if line.startswith("packages differ from ")
        or re.match(r"^\S+ \S+: (grade |requirement |missing from |not listed )", line)
    )
    if run.returncode and not details:
        details = tuple((run.stderr or run.stdout).splitlines()[-8:])
    return PinCheck("matches" if run.returncode == 0 else "differs", details)


def fetch_text(url: str) -> str:
    with urlopen(url, timeout=30) as response:
        return cast(bytes, response.read()).decode()


def release_metadata(name: str, language: str) -> JsonObject:
    url = (
        f"https://pypi.org/pypi/{quote(name, safe='')}/json"
        if language == "python"
        else f"https://registry.npmjs.org/{quote(name, safe='')}/latest"
    )
    with urlopen(url, timeout=30) as response:
        document = cast(JsonObject, json.load(response))
    return cast(JsonObject, document["info"]) if language == "python" else document


def resolve_pins(root: Path, manifest: ShimManifest, metadata: JsonObject) -> dict[str, str]:
    version = cast(str, metadata["version"])
    if manifest.language == "javascript":
        return {
            name: version
            if name == manifest.primary_package
            else cast(str, release_metadata(name, manifest.language)["version"])
            for name in manifest.packages
        }
    requirements = python_requirements(
        manifest, version, cast(list[str], metadata.get("requires_dist") or [])
    )
    resolved = command(
        root,
        "uv",
        "pip",
        "compile",
        "-",
        "--python-version",
        envs.PYTHON,
        "--no-header",
        "--no-annotate",
        "--quiet",
        input="\n".join(requirements) + "\n",
    )
    if resolved.returncode:
        lines = (resolved.stderr.strip() or resolved.stdout.strip()).splitlines()
        raise envs.RunError(f"cannot resolve: {lines[0] if lines else 'uv pip compile failed'}")
    return parse_compile_output(resolved.stdout, manifest.packages)


def bump(root: Path, name: str, upstream: Sequence[JsonObject]) -> Update | str | None:
    before = git(root, "rev-parse", "HEAD")
    version = "unknown"
    path = None
    try:
        shim_dir = envs.find_library(root, name)
        manifest_path = shim_dir / "wiretruth-shim.json"
        manifest = formats.load_shim_manifest(manifest_path)
        metadata = release_metadata(manifest.primary_package, manifest.language)
        version = cast(str, metadata["version"])
        pins = resolve_pins(root, manifest, metadata)
        if pins == manifest.packages:
            return None
        old = results.load_results_grades(
            results.results_path(root, name, manifest.packages[manifest.primary_package])
        )
        path = results.results_path(root, name, pins[manifest.primary_package])
        # Before the run: results copy the notes and links of the manifest.
        text, stale_links = update_links(
            replace_pins(manifest_path.read_text(), manifest.packages, pins),
            manifest.packages[manifest.primary_package],
            pins[manifest.primary_package],
        )
        manifest_path.write_text(text)
        if formats.load_shim_manifest(manifest_path).packages != pins:
            raise ValueError("rewritten manifest does not match resolved pins")
        paths = [str(manifest_path)]
        if manifest.language == "javascript":
            package = shim_dir / "package.json"
            package.write_text(replace_pins(package.read_text(), manifest.packages, pins))
            checked(
                root,
                "npm",
                "install",
                "--package-lock-only",
                "--ignore-scripts",
                "--no-audit",
                "--no-fund",
                "--prefix",
                str(shim_dir),
            )
            paths.extend([str(package), str(shim_dir / "package-lock.json")])
        commit(root, f"chore(shims): bump {name} to {version}", *paths)
        build_env(root, name)
        run = offline_run(root, name, "--write-results")
        if run.returncode:
            harness = [
                line for line in run.stdout.splitlines() if f"{GLYPHS['HARNESS']} HARNESS" in line
            ][:3]
            raise envs.RunError(
                " / ".join([f"run exited {run.returncode}: {failure(run)}", *harness])
            )
        new = results.load_results_grades(path)
        commit(root, f"chore(results): {name} {version}", str(path))
        return Update(
            old,
            new,
            results.package_changes(manifest.packages, pins),
            grade_changes(old, new, upstream),
            new_red_cells(new, upstream),
            stale_links,
        )
    except (OSError, ValueError, KeyError) as error:
        git(root, "reset", "--hard", before)
        if path is not None and path.exists():
            tracked = command(root, "git", "ls-files", "--error-unmatch", "--", str(path))
            if tracked.returncode:
                path.unlink()
        return f"skipped {name} {version}: {error}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lib", action="append", default=[])
    parser.add_argument("--out", type=Path, default=Path(".wiretruth/weekly"))
    args = parser.parse_args(argv)
    root, out = Path.cwd(), args.out.resolve()
    date = datetime.now(UTC).strftime("%Y-%m-%d")
    updates: list[Update] = []
    skipped: list[str] = []
    checks: dict[str, PinCheck] = {}
    up_to_date: list[str] = []
    changed = False
    try:
        base = git(root, "rev-parse", "HEAD")
        if git(root, "status", "--porcelain"):
            raise envs.RunError("weekly needs a clean checkout")
        git(root, "checkout", "-b", "weekly")
        names = sorted(
            set(args.lib)
            if args.lib
            else {
                path.parent.name
                for path in (root / "shims").glob("*/*/wiretruth-shim.json")
                if formats.load_shim_manifest(path).primary_package != "wiretruth"
            }
        )
        upstream = cast(
            list[JsonObject], formats.load_document("upstream", root / "results/upstream.json")
        )
        for name in names:
            print(f"Checking committed pins: {name}", flush=True)
            checks[name] = check_pins(root, name)
        for name in names:
            print(f"Checking latest release: {name}", flush=True)
            outcome = bump(root, name, upstream)
            if isinstance(outcome, Update):
                updates.append(outcome)
            elif outcome is None:
                up_to_date.append(name)
            else:
                skipped.append(outcome)
        if updates:
            changelog = root / "CHANGELOG.md"
            changelog.write_text(
                insert_changelog(
                    changelog.read_text(), [changelog_bullet(item) for item in updates]
                )
            )
            commit(root, f"docs(changelog): weekly run {date}", str(changelog))
            out.mkdir(parents=True, exist_ok=True)
            (out / "weekly.bundle").unlink(missing_ok=True)
            git(root, "bundle", "create", str(out / "weekly.bundle"), f"{base}..weekly")
            changed = True
    except (OSError, ValueError, KeyError) as error:
        skipped.append(f"weekly: {error}")
    server, repository, run_id = (
        os.environ.get(key) for key in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID")
    )
    run_url = (
        f"{server}/{repository}/actions/runs/{run_id}"
        if all((server, repository, run_id))
        else None
    )
    body = pr_body(updates, skipped, checks, up_to_date, run_url)
    out.mkdir(parents=True, exist_ok=True)
    (out / "pr-body.md").write_text(body)
    (out / "blocked").unlink(missing_ok=True)
    if changed and any(update.red for update in updates):
        (out / "blocked").touch()
    print(body.replace("## ", "").replace("`", ""), end="")
    for variable, value in (
        ("GITHUB_STEP_SUMMARY", body),
        ("GITHUB_OUTPUT", f"changed={'true' if changed else 'false'}\ndate={date}\n"),
    ):
        if os.environ.get(variable):
            with Path(os.environ[variable]).open("a") as stream:
                stream.write(value)
    return int(bool(skipped) or any(check.status != "matches" for check in checks.values()))


if __name__ == "__main__":
    raise SystemExit(main())
