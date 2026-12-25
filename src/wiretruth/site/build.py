"""Build deterministic, self-contained pages from suite and results data."""

from __future__ import annotations

import json
import re
import shutil
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import replace
from datetime import datetime
from html import escape
from importlib import resources
from importlib.resources.abc import Traversable
from pathlib import Path
from string import Template
from typing import NamedTuple, cast

from wiretruth.catalog import load_suite
from wiretruth.formats import (
    BugClass,
    Fixture,
    JsonObject,
    JsonValue,
    Scenario,
    ShimManifest,
    load_bug_classes,
    load_document,
    load_shim_manifest,
)
from wiretruth.grading import RULES, Grade
from wiretruth.lint import SetupError
from wiretruth.providers import PROVIDERS
from wiretruth.runner import GLYPHS

REPO_URL = "https://github.com/kartsan03/wiretruth"
SITE_URL = "https://kartsan03.github.io/wiretruth"
TAGLINE = (
    "Replays real LLM provider responses through LLM SDKs and checks whether each SDK reports "
    "what actually happened."
)
UPSTREAM_URL = f"{REPO_URL}/blob/main/results/upstream.json"
MEANINGS = {
    "PASS": "Reports what happened: meets every MUST requirement of the scenario.",
    "LOSSY": (
        "Doesn't contradict what happened, but you only find it in raw metadata, or not at all."
    ),
    "WRONG": "Reports something that contradicts what happened.",
    "CRASH": "Fails with an internal error, such as a KeyError in its own parser.",
    "HANG": "Doesn't return after the whole response was sent.",
    "UNSUPPORTED": (
        "The library doesn't support this provider or feature, according to its documentation."
    ),
    "HARNESS": "Our problem, not the library's.",
}
BAR_GRADES = ("PASS", "LOSSY", "WRONG", "CRASH", "HANG", "HARNESS")
REPLAY_SCENARIO = "stream.missing-finish"
SEVERITY = {"PASS": 0, "LOSSY": 1, "WRONG": 2, "CRASH": 2, "HANG": 2}


class Library(NamedTuple):
    name: str
    versions: list[JsonObject]  # newest first
    cells: dict[tuple[str, str], JsonObject]
    manifest: ShimManifest | None


class Fix(NamedTuple):
    """One cell whose grade improved between two consecutive runs that span the fixed release."""

    library: str
    entry: JsonObject
    scenario: str
    provider: str
    before: JsonObject  # results document
    after: JsonObject  # results document


def _html(source: str, *, fragments: Mapping[str, str] | None = None, **values: object) -> str:
    """Escape every data substitution; fragments contain only HTML already rendered here."""
    substitutions = {key: escape(str(value), quote=True) for key, value in values.items()}
    substitutions.update(fragments or {})
    return Template(source).substitute(substitutions)


def _template(name: str, *, fragments: Mapping[str, str], **values: object) -> str:
    source = (resources.files("wiretruth.site") / "templates" / name).read_text(encoding="utf-8")
    return _html(source, fragments=fragments, **values)


def _object(value: JsonValue) -> JsonObject:
    return cast(JsonObject, value)


def _objects(doc: JsonObject, key: str) -> list[JsonObject]:
    return cast(list[JsonObject], doc.get(key) or [])


def _text(doc: JsonObject, key: str) -> str:
    return cast(str, doc[key])


def _version(doc: JsonObject) -> str:
    return _text(_object(doc["library"]), "version")


def _version_key(version: str) -> tuple[tuple[int, ...], bool, str]:
    """Order by the numeric release; a suffix such as ``rc1`` or ``-beta.2`` sorts before it."""
    match = re.match(r"\d+(?:\.\d+)*", version)
    numbers = match.group(0) if match else ""
    suffix = version[len(numbers) :]
    return tuple(int(part) for part in numbers.split(".") if part), not suffix, suffix


def _cell_map(doc: JsonObject) -> dict[tuple[str, str], JsonObject]:
    return {
        (_text(cell, "scenario"), _text(cell, "provider")): cell for cell in _objects(doc, "cells")
    }


def _libraries(root: Path) -> list[Library]:
    libraries = []
    for directory in sorted((root / "results").iterdir()):
        if not directory.is_dir():
            continue
        versions = [
            _object(load_document("results", path)) for path in sorted(directory.glob("*.json"))
        ]
        if not versions:
            continue
        versions.sort(key=lambda doc: _version_key(_version(doc)), reverse=True)
        manifest = None
        for path in sorted((root / "shims").glob(f"*/{directory.name}/wiretruth-shim.json")):
            candidate = load_shim_manifest(path)
            if candidate.name == directory.name:
                manifest = candidate
                break
        libraries.append(Library(directory.name, versions, _cell_map(versions[0]), manifest))
    return libraries


def _fix_releases(fixed_in: str) -> list[tuple[str | None, str]]:
    """Parse ``fixed_in``: a version of the library itself, or ``<package> <version>`` pairs."""
    version = r"v?(\d+(?:\.\d+)+(?:-?[A-Za-z][\w.-]*)?)"
    if own := re.match(version, fixed_in):
        return [(None, own[1])]
    return re.findall(rf"([@\w/.-]+) {version}", fixed_in)


def _spans_fix(before: JsonObject, after: JsonObject, fixed_in: str) -> bool:
    """Whether a release named in ``fixed_in`` was installed in ``after`` but not in ``before``."""

    def installed(doc: JsonObject, package: str | None) -> str | None:
        if package is None:
            return _version(doc)
        packages = _object(_object(doc["run"]).get("packages") or {})
        return cast(str | None, packages.get(package))

    for package, release in _fix_releases(fixed_in):
        old, new = installed(before, package), installed(after, package)
        if old and new and _version_key(old) < _version_key(release) <= _version_key(new):
            return True
    return False


def _graded(cell: JsonObject) -> tuple[JsonValue, set[str]]:
    return cell["fixture"], {
        _text(requirement, "id") for requirement in _objects(cell, "requirements")
    }


def verified_fixes(libraries: Iterable[Library], upstream: Iterable[JsonObject]) -> list[Fix]:
    """Return the cells that improved when a released upstream fix arrived.

    A ``released`` status is not enough. The grade must improve between two consecutive runs, and
    the fixed release must arrive between the same two runs. Both runs must also grade the same
    fixture and requirement ids. A check rewritten under the same id leaves no trace in the results.
    """
    by_name = {library.name: library for library in libraries}
    fixes = []
    for entry in upstream:
        library = by_name.get(_text(entry, "library"))
        if library is None or entry["status"] != "released" or not entry["fixed_in"]:
            continue
        for after, before in zip(library.versions, library.versions[1:], strict=False):
            if not _spans_fix(before, after, _text(entry, "fixed_in")):
                continue
            old, new = _cell_map(before), _cell_map(after)
            for scenario in cast(list[str], entry["scenarios"]):
                for provider in cast(list[str], entry["providers"]):
                    pair = scenario, provider
                    if pair not in old or pair not in new:
                        continue
                    was = SEVERITY.get(_text(old[pair], "grade"))
                    now = SEVERITY.get(_text(new[pair], "grade"))
                    if was is None or now is None or now >= was:
                        continue
                    if _graded(old[pair]) == _graded(new[pair]):
                        fixes.append(Fix(library.name, entry, *pair, before, after))
    return fixes


def _label(cell: JsonObject | None) -> str:
    if cell is None:
        return "not covered"
    grade = cast(Grade, cell["grade"])
    return f"{GLYPHS[grade]} {grade}"


def _grade_class(grade: str) -> str:
    return grade.lower().replace(" ", "-")


def _grade(cell: JsonObject | None) -> str:
    return _html(
        '<span class="grade $cls">$label</span>',
        cls=_grade_class(_text(cell, "grade") if cell else "not covered"),
        label=_label(cell),
    )


def _cell_path(library: str, scenario: str, provider: str) -> str:
    return f"cells/{library}/{scenario}/{provider}.html"


def _link(href: str, label: str) -> str:
    return _html('<a href="$href">$label</a>', href=href, label=label)


def _table(headers: Iterable[str], rows: Iterable[Iterable[str]]) -> str:
    headers = list(headers)
    short = {"Level", "Status", "Grade", "Tier", "Provider", "Version", "Check"}
    short |= {"Library", "Before → after", "Verified", "Reported by", "Upstream"}
    classes = ["short" if label in short else "" for label in headers]
    classes = [
        f"{cls} num" if label == "Version" else cls
        for label, cls in zip(headers, classes, strict=True)
    ]
    head = "".join(
        _html('<th scope="col" class="$cls">$label</th>', cls=cls, label=label)
        for label, cls in zip(headers, classes, strict=True)
    )
    body = "".join(
        _html(
            "<tr>$cells</tr>",
            fragments={
                "cells": "".join(
                    _html('<td class="$cls">$cell</td>', fragments={"cell": c}, cls=cls)
                    for c, cls in zip(row, classes, strict=True)
                )
            },
        )
        for row in rows
    )
    return _html(
        '<div class="table-wrap"><table><thead><tr>$head</tr></thead>'
        "<tbody>$body</tbody></table></div>",
        fragments={"head": head, "body": body},
    )


def _escaped(value: object) -> str:
    return _html("$value", value=value)


def _legend() -> str:
    return _table(
        ["Grade", "Meaning"],
        (
            [
                _html(
                    '<span class="grade $cls">$label</span>',
                    cls=_grade_class(grade),
                    label=f"{GLYPHS[cast(Grade, grade)]} {grade}",
                ),
                _escaped(meaning),
            ]
            for grade, meaning in MEANINGS.items()
        ),
    )


def _evidence(cell: JsonObject) -> str:
    grade = _text(cell, "grade")
    observation = _object(cell.get("observation") or {})
    if grade == "PASS":
        return "Every MUST requirement is satisfied."
    if grade == "UNSUPPORTED" and observation.get("unsupported_reason"):
        return _text(observation, "unsupported_reason")
    status = {"WRONG": "CONTRADICTED", "LOSSY": "NOT_OBSERVABLE"}.get(grade)
    if status:
        for requirement in _objects(cell, "requirements"):
            if requirement["level"] == "MUST" and requirement["status"] == status:
                return " ".join(_text(requirement, "evidence").splitlines())
    return " ".join(cast(list[str], cell["notes"])[0].splitlines()) if cell["notes"] else grade


def _summary(library: Library, pairs: list[tuple[str, str]]) -> str:
    counts = Counter(
        _text(library.cells[pair], "grade") if pair in library.cells else "not covered"
        for pair in pairs
    )
    segments, pills = [], []
    for grade in BAR_GRADES:
        if not counts[grade]:
            continue
        cls = _grade_class(grade)
        segments.append(
            _html(
                '<span class="segment $cls" data-grade="$cls" style="flex-grow: $count"></span>',
                cls=cls,
                count=counts[grade],
            )
        )
        pills.append(
            _html(
                '<button type="button" class="grade-pill $cls" data-grade="$cls">'
                '<span class="dot" aria-hidden="true"></span>$grade <span>$count</span></button>',
                cls=cls,
                grade=grade,
                count=counts[grade],
            )
        )
    exclusions = []
    if counts["UNSUPPORTED"]:
        exclusions.append(f"{counts['UNSUPPORTED']} unsupported")
    if counts["not covered"]:
        exclusions.append(f"{counts['not covered']} not covered")
    return _html(
        '<article class="meter"><div class="meter-heading"><a href="#library-$name">'
        '$name <span class="muted">$version</span></a><p class="pass-count">'
        "<strong data-ui-number>$passed</strong> <span>of $total pass</span></p></div>"
        '<div class="bar" role="img" aria-label="$description">$segments</div>'
        '$exclusions<div class="grade-pills">$pills</div></article>',
        fragments={
            "segments": "".join(segments),
            "pills": "".join(pills),
            "exclusions": _html(
                '<p class="exclusions muted">$text</p>', text=" · ".join(exclusions)
            )
            if exclusions
            else "",
        },
        name=library.name,
        version=_version(library.versions[0]),
        passed=counts["PASS"],
        total=sum(counts[grade] for grade in BAR_GRADES),
        description=", ".join(f"{grade}: {counts[grade]}" for grade in BAR_GRADES if counts[grade]),
    )


def _filters(groups: Mapping[str, Iterable[str]]) -> str:
    return "".join(
        _html(
            '<fieldset><legend>$label</legend><div class="toggle-track">$options</div></fieldset>',
            label=group.capitalize(),
            fragments={
                "options": "".join(
                    _html(
                        '<label class="toggle"><input type="radio" name="$group" value="$value"'
                        " $checked><span>$label</span></label>",
                        group=group,
                        value=value,
                        label=value or "All",
                        checked="checked" if not value else "",
                    )
                    for value in ["", *values]
                )
            },
        )
        for group, values in groups.items()
    )


def _index(
    families: dict[str, list[Scenario]],
    fixtures: dict[str, Fixture],
    libraries: list[Library],
    bugs: Mapping[tuple[str, str], list[Fix]],
) -> str:
    pairs = [
        (scenario.id, provider)
        for scenarios in families.values()
        for scenario in scenarios
        for provider in sorted(scenario.providers)
    ]
    columns = []
    for library in libraries:
        counts = Counter(_text(c, "grade") for pair, c in library.cells.items() if pair in pairs)
        columns.append(
            _html(
                '<th scope="col" id="library-$name" data-library="$name">$name $version'
                "<small>$counts</small></th>",
                name=library.name,
                version=_version(library.versions[0]),
                counts=" · ".join(
                    f"{counts[grade]} {GLYPHS[cast(Grade, grade)]}"
                    for grade in (*BAR_GRADES, "UNSUPPORTED")
                    if counts[grade]
                ),
            )
        )
    rows = []
    tip = 0
    for family, scenarios in families.items():
        rows.append(
            _html(
                '<tr class="family" data-family="$family"><th colspan="$span" scope="rowgroup">'
                "$family</th></tr>",
                family=family,
                span=len(libraries) + 1,
            )
        )
        for scenario in scenarios:
            rows.append(
                _html(
                    '<tr class="scenario" data-family="$family" data-scenario="$scenario">'
                    '<th colspan="$span" scope="rowgroup"><a href="scenarios/$scenario.html">'
                    '<code>$scenario</code> <span class="muted">$title</span></a></th></tr>',
                    family=family,
                    scenario=scenario.id,
                    title=scenario.title,
                    span=len(libraries) + 1,
                )
            )
            for provider in sorted(scenario.providers):
                fixture = fixtures.get(f"{provider}/{scenario.id}")
                tier = fixture.tier if fixture else "no fixture"
                marker = (
                    _html('<span class="badge">$tier</span>', tier=tier)
                    if tier != "recorded"
                    else ""
                )
                cells = []
                for library in libraries:
                    cell = library.cells.get((scenario.id, provider))
                    anchor = f"{library.name}/{scenario.id}/{provider}"
                    if cell is None:
                        cells.append(
                            _html(
                                '<td id="$anchor" data-library="$library" class="not-covered">'
                                '<span class="sr-only">not covered</span></td>',
                                anchor=anchor,
                                library=library.name,
                            )
                        )
                        continue
                    tip += 1
                    cells.append(
                        _html(
                            '<td id="$anchor" data-library="$library" class="result $cls">'
                            '<a class="cell-link grade $cls" href="$href"'
                            ' aria-describedby="tip-$tip">'
                            "$label</a>"
                            '<span role="tooltip" id="tip-$tip">$evidence</span></td>',
                            anchor=anchor,
                            library=library.name,
                            cls=_grade_class(_text(cell, "grade")),
                            href=_cell_path(library.name, scenario.id, provider),
                            tip=tip,
                            label=_label(cell),
                            evidence=_evidence(cell),
                        )
                    )
                rows.append(
                    _html(
                        '<tr class="matrix-row" data-family="$family" data-provider="$provider"'
                        ' data-tier="$tier" data-scenario="$scenario">'
                        '<th scope="row" class="short">$provider $marker</th>'
                        "$cells</tr>",
                        fragments={"marker": marker, "cells": "".join(cells)},
                        family=family,
                        provider=provider,
                        tier=tier,
                        scenario=scenario.id,
                    )
                )
    current = [library.versions[0] for library in libraries]
    updated = max(
        (datetime.fromisoformat(_text(_object(doc["run"]), "at")) for doc in current),
        default=None,
    )
    return _template(
        "index.html",
        fragments={
            "summaries": "".join(_summary(library, pairs) for library in libraries),
            "filters": _filters(
                {
                    "provider": sorted({provider for _, provider in pairs}),
                    "family": families,
                    "tier": ["recorded", "documented", "derived"],
                    "library": [library.name for library in libraries],
                }
            ),
            "columns": "".join(columns),
            "rows": "".join(rows),
            "legend": _legend(),
            "fixed": _html(
                '<p><a href="fixed.html">$summary reproduced here and fixed upstream</a></p>',
                summary=_fixed_summary(bugs),
            )
            if bugs
            else "",
        },
        updated=updated.date().isoformat() if updated else "unavailable",
    )


def _run_date(doc: JsonObject) -> str:
    return datetime.fromisoformat(_text(_object(doc["run"]), "at")).date().isoformat()


def _bugs(fixes: Iterable[Fix]) -> dict[tuple[str, str], list[Fix]]:
    """Group fixes into bugs: one per library and upstream issue, latest verification first."""
    bugs: dict[tuple[str, str], list[Fix]] = {}
    for fix in fixes:
        link = cast(str | None, fix.entry["issue"] or fix.entry["pr"])
        # Without a link, only the entry itself tells two bugs apart.
        key = fix.library, link or f"{fix.entry['scenarios']} {fix.entry['providers']}"
        bugs.setdefault(key, []).append(fix)
    newest_first = sorted(
        bugs, key=lambda key: max(_run_date(fix.after) for fix in bugs[key]), reverse=True
    )
    return {key: bugs[key] for key in newest_first}


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def _fixed_summary(bugs: Mapping[tuple[str, str], list[Fix]]) -> str:
    libraries = len({library for library, _ in bugs})
    return f"{_count(len(bugs), 'bug')} in {_count(libraries, 'SDK')}"


def _fixed(bugs: Mapping[tuple[str, str], list[Fix]], titles: Mapping[str, str]) -> str:
    rows = []
    for (library, _), fixes in bugs.items():
        entry = fixes[0].entry
        steps: dict[tuple[str, str, str, str], list[Fix]] = {}
        for fix in fixes:
            pair = fix.scenario, fix.provider
            was, now = _cell_map(fix.before)[pair], _cell_map(fix.after)[pair]
            step = _version(fix.before), _grade(was), _version(fix.after), _grade(now)
            steps.setdefault(step, []).append(fix)
        pulls = dict.fromkeys(cast(str, fix.entry["pr"]) for fix in fixes if fix.entry["pr"])
        links = [_link(cast(str, entry["issue"]), "Issue")] if entry["issue"] else []
        links += [_link(url, f"PR #{url.rsplit('/', 1)[-1]}") for url in pulls]
        rows.append(
            [
                _escaped(library),
                "".join(
                    _html(
                        '<p><a href="scenarios/$id.html">$title</a><small><code>$id</code></small>'
                        "</p>",
                        id=scenario,
                        title=titles[scenario],
                    )
                    if scenario in titles  # a retired scenario has no page
                    else _html("<p><code>$id</code></p>", id=scenario)
                    for scenario in dict.fromkeys(fix.scenario for fix in fixes)
                ),
                "".join(
                    _html(
                        "<p>$before $was → $after $now<small>$providers</small></p>",
                        fragments={"was": was, "now": now},
                        before=before,
                        after=after,
                        providers=", ".join(sorted({fix.provider for fix in step})),
                    )
                    for (before, was, after, now), step in steps.items()
                ),
                _escaped(max(_run_date(fix.after) for fix in fixes)),
                _escaped(entry.get("found_by") or "not stated"),
                "<br>".join(links),
            ]
        )
    reporters = Counter(fixes[0].entry.get("found_by") for fixes in bugs.values())
    cells = len({(fix.library, fix.scenario, fix.provider) for f in bugs.values() for fix in f})
    return _template(
        "fixed.html",
        fragments={
            "table": _table(
                ["Library", "Scenario", "Before → after", "Verified", "Reported by", "Upstream"],
                rows,
            )
            if rows
            else "<p>These results have no verified fix yet.</p>"
        },
        summary=_fixed_summary(bugs),
        cells=_count(cells, "cell"),
        ours=reporters["wiretruth"],
        others=reporters["others"],
        validation=f"{REPO_URL}/blob/main/docs/validation.md",
        upstream=UPSTREAM_URL,
    )


def _first_tested(library: Library, pair: tuple[str, str]) -> JsonObject | None:
    """Return the oldest results that grade this cell against what the newest results use.

    A run without an observation, such as a HANG, has no requirements to compare.
    """
    if pair not in library.cells:
        return None
    fixture, requirements = _graded(library.cells[pair])
    for doc in reversed(library.versions):
        if cell := _cell_map(doc).get(pair):
            old_fixture, old = _graded(cell)
            if old_fixture == fixture and (not old or not requirements or old == requirements):
                return doc
    return None


def _holds(fix: Fix, newest: JsonObject) -> bool:
    """Whether the newest grade is still at least as good as the one the fix brought."""
    fixed = _text(_cell_map(fix.after)[fix.scenario, fix.provider], "grade")
    now = SEVERITY.get(_text(newest, "grade"))
    return now is not None and now <= SEVERITY[fixed]


def _told(cell: JsonObject) -> str:
    """Say in one sentence what the caller of the library learned about the end of the stream."""
    observation = _object(cell.get("observation") or {})
    if cell["grade"] == "UNSUPPORTED":
        return "Doesn't support this API."
    if observation.get("outcome") not in {"returned", "raised"}:
        return _escaped(_evidence(cell))
    finish = _object(observation["finish"])["value"]
    completed = _object(observation["stream"])["completed"]
    if observation.get("error"):
        name = _text(_object(observation["error"]), "type").rsplit(".", 1)[-1]
        if observation["outcome"] == "raised":
            return _html("Raised <code>$name</code>.", name=name)
        contradiction = ""
        if finish == "stop":
            contradiction = ", but also finish reason <code>stop</code>"
        elif completed:
            contradiction = ", but also a complete stream"
        return _html(
            "Reported the error <code>$name</code>$contradiction.",
            fragments={"contradiction": contradiction},
            name=name,
        )
    if completed is False:
        if finish and finish != "none":
            return _html(
                "Reported finish reason <code>$finish</code>, but also an incomplete stream.",
                finish=finish,
            )
        return "Lets the caller see that the stream is incomplete."
    if finish:
        ending = "a complete stream with finish reason" if completed else "finish reason"
        return _html("Reported $ending <code>$finish</code>.", ending=ending, finish=finish)
    if completed:
        return "Reported a complete stream."
    return "Ended normally, with no finish reason and no error."


def _steps(fixture: Fixture) -> list[tuple[str, str]]:
    """Pair each event with the text it adds, read by the parser that grades the libraries."""
    exchange = fixture.exchanges[0]
    steps, seen = [], ""
    for index, event in enumerate(exchange.body.parts, 1):
        partial = replace(exchange, body=replace(exchange.body, parts=exchange.body.parts[:index]))
        truth = PROVIDERS[fixture.provider].extract_truth([partial], fixture.provenance.request)
        text = cast(str | None, truth["text"]) or ""
        steps.append((event, text.removeprefix(seen)))
        seen = text
    return steps


def _excerpt(event: str, value: str | None) -> str:
    """Put an event on one line that starts just before the string ``value``, if it has it."""
    line = " ".join(event.splitlines()).strip()
    # The colon keeps a value such as "," from matching the gap between two other strings.
    quoted = re.escape(json.dumps(value, ensure_ascii=False))
    found = re.search(rf":\s*{quoted}", line) if value else None
    start = max(0, found.start() - 22) if found else 0
    return ("…" if start else "") + line[start:]


def _numbered(urls: Iterable[str]) -> str:
    return ", ".join(_link(url, f"#{url.rsplit('/', 1)[-1]}") for url in dict.fromkeys(urls))


def _context(
    library: str,
    pair: tuple[str, str],
    cell: JsonObject,
    fixes: list[Fix],
    upstream: list[JsonObject],
) -> str:
    """Say what upstream did about the newest cell: fixed it, documented it as intended, or both."""
    notes = []
    if pulls := _numbered(
        cast(str, fix.entry["pr"])
        for fix in fixes
        if (fix.library, fix.scenario, fix.provider) == (library, *pair)
        and fix.entry["pr"]
        and _holds(fix, cell)
    ):
        notes.append(f"<small>Fixed upstream in {pulls}</small>")
    scenario, provider = pair
    for entry in upstream:
        if (
            SEVERITY.get(_text(cell, "grade"))
            and entry["library"] == library
            and entry["status"] == "documented-behavior"
            and scenario in cast(list[str], entry["scenarios"])
            and provider in cast(list[str], entry["providers"])
        ):
            links = _numbered(cast(str, entry[key]) for key in ("issue", "pr") if entry[key])
            see = f": {links}" if links else ""
            notes.append(f"<small>The maintainers document this as intended{see}</small>")
    return "".join(notes)


def _stream(
    provider: str,
    fixtures: Mapping[str, Fixture],
    libraries: list[Library],
    fixes: list[Fix],
    upstream: list[JsonObject],
) -> str:
    fixture = fixtures[f"{provider}/{REPLAY_SCENARIO}"]
    pair = REPLAY_SCENARIO, provider
    steps = _steps(fixture)
    source = fixtures.get(fixture.derived_from.fixture) if fixture.derived_from else None
    removed: tuple[str, ...] = ()
    if source and source.exchanges[0].body.parts[: len(steps)] == fixture.exchanges[0].body.parts:
        removed = source.exchanges[0].body.parts[len(steps) :]
    rows = []
    for library in libraries:
        first, newest = _first_tested(library, pair), library.cells.get(pair)
        if first is None or newest is None:
            rows.append([_escaped(library.name), _grade(None), _grade(None)])
            continue
        cells = []
        for doc in (first, library.versions[0]):
            cell = _cell_map(doc)[pair]
            is_newest = doc is library.versions[0]
            grade = _grade(cell)
            if is_newest:
                href = _cell_path(library.name, *pair)
                grade = _html('<a href="$href">$grade</a>', fragments={"grade": grade}, href=href)
            cells.append(
                _html(
                    '<p class="told"><span>$version</span> $grade</p><p>$told</p>$context',
                    fragments={
                        "grade": grade,
                        "told": _told(cell),
                        "context": _context(library.name, pair, cell, fixes, upstream)
                        if is_newest
                        else "",
                    },
                    version=_version(doc),
                )
            )
        rows.append([_escaped(library.name), *cells])
    return _html(
        '<section id="$provider" class="stream"><h2>$provider</h2><div class="replay">'
        '<div class="comparison-panel"><h3>What the provider sent</h3>'
        '<p class="reply">$reply</p><ol class="events">$events</ol>'
        '<div class="ending"><p><strong>The response ends here.</strong> The connection closes '
        "normally. No finish signal, no error.</p>$removed</div></div>"
        '<div class="comparison-panel"><h3>What each SDK told its caller</h3>$table</div>'
        "</div></section>",
        fragments={
            "reply": "".join(_html("<span>$text</span>", text=text) for _, text in steps),
            "events": "".join(
                _html("<li><code>$event</code></li>", event=_excerpt(event, text))
                for event, text in steps
            ),
            "removed": _html(
                '<p class="muted">Cut from the $tier response for this test:</p>'
                '<ul class="events">$items</ul>',
                fragments={
                    "items": "".join(
                        _html(
                            "<li><del><code>$event</code></del></li>",
                            event=_excerpt(event, source.truth.raw_finish),
                        )
                        for event in removed
                    )
                },
                tier=source.tier,
            )
            if source and removed
            else "",
            "table": _table(["Library", "First tested", "Newest tested"], rows),
        },
        provider=provider,
    )


def _replay(
    scenario: Scenario | None,
    fixtures: Mapping[str, Fixture],
    libraries: list[Library],
    fixes: list[Fix],
    upstream: list[JsonObject],
) -> str:
    providers = [
        provider
        for provider in (scenario.providers if scenario else ())
        if f"{provider}/{REPLAY_SCENARIO}" in fixtures
    ]
    if not providers:
        return (
            '<header class="intro"><h1>Replay</h1>'
            "<p>This suite has no stream to replay.</p></header>"
        )
    first, newest = Counter[str](), Counter[str]()
    for library in libraries:
        for provider in providers:
            pair = REPLAY_SCENARIO, provider
            if doc := _first_tested(library, pair):
                first[_text(_cell_map(doc)[pair], "grade")] += 1
                newest[_text(library.cells[pair], "grade")] += 1

    def missed(counts: Counter[str]) -> str:
        return f"{sum(counts[grade] for grade in SEVERITY if grade != 'PASS')} of " + str(
            sum(counts[grade] for grade in SEVERITY)
        )

    return _template(
        "replay.html",
        fragments={
            "providers": "".join(
                _html(
                    '<label class="toggle"><input type="radio" name="provider" value="$provider"'
                    " $checked><span>$provider</span></label>",
                    provider=provider,
                    checked="" if index else "checked",
                )
                for index, provider in enumerate(providers)
            ),
            "streams": "".join(
                _stream(provider, fixtures, libraries, fixes, upstream) for provider in providers
            ),
        },
        first=missed(first),
        newest=missed(newest),
        scenario=REPLAY_SCENARIO,
    )


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True)


def _fact_value(label: str, value: JsonValue) -> str:
    if isinstance(value, str):
        return _html('<div class="plain-value">$value</div>', value=value)
    if label in {"text", "error"} and isinstance(value, dict):
        return _facts(value)
    return _html("<pre>$value</pre>", value=_json(value))


def _facts(values: Mapping[str, JsonValue]) -> str:
    return _html(
        '<dl class="facts">$rows</dl>',
        fragments={
            "rows": "".join(
                _html(
                    "<div><dt>$label</dt><dd>$value</dd></div>",
                    fragments={"value": _fact_value(label, value)},
                    label=label.replace("_", " ").capitalize(),
                )
                for label, value in values.items()
            )
        },
    )


def _wire(fixture: Fixture) -> str:
    excerpts = []
    for exchange in fixture.exchanges:
        body = exchange.body
        if body.kind == "json":
            text = json.dumps(body.data, ensure_ascii=False, indent=2)  # the provider's key order
        elif body.kind == "text":
            text = str(body.data)
        else:
            text = "\n".join(body.parts)
        content_type = next(
            (value for key, value in exchange.headers.items() if key.lower() == "content-type"), ""
        )
        excerpts.append(
            f"status: {exchange.status}\ncontent-type: {content_type}\nbody ({body.kind}):\n{text}"
            + ("\nend: abort" if exchange.end == "abort" else "")
        )
    return "\n\n".join(excerpts)


def _provenance(fixture: Fixture) -> str:
    p = fixture.provenance
    rows: list[tuple[str, str]] = []
    if fixture.tier == "recorded":
        rows.extend(
            (label, _escaped(value or "unavailable"))
            for label, value in [
                ("Recorded at", p.recorded_at),
                ("Requested model", p.requested_model),
                ("Returned model", p.returned_model),
            ]
        )
        if p.ci_run:
            rows.append(("CI run", _link(p.ci_run, p.ci_run)))
    if p.source_url:
        rows.append(("Source", _link(p.source_url, p.source_url)))
    if fixture.derived_from:
        d = fixture.derived_from
        rows.extend(
            (label, _escaped(value))
            for label, value in [
                ("Transform", d.transform),
                ("Source fixture", d.fixture),
                ("Rationale", d.rationale),
            ]
        )
        rows.append(("Evidence", _link(d.evidence_url, d.evidence_url)))
    if p.notes:
        rows.append(("Notes", _escaped(p.notes)))
    return _html(
        '<p><span class="badge">$tier</span> <code>$id</code></p>$table',
        fragments={"table": _table(["Provenance", "Value"], rows)},
        tier=fixture.tier,
        id=fixture.id,
    )


def _upstream(entries: list[JsonObject], library: str, scenario: str, provider: str) -> str:
    reports = []
    for entry in entries:
        if (
            entry["library"] != library
            or scenario not in cast(list[str], entry["scenarios"])
            or provider not in cast(list[str], entry["providers"])
        ):
            continue
        links = " · ".join(
            _link(_text(entry, key), label)
            for key, label in [("issue", "Issue"), ("pr", "PR")]
            if entry[key]
        )
        reports.append(
            _html(
                '<article class="upstream"><p><span class="badge">$status</span> $links</p>'
                "<p>Fixed in: $fixed</p><p>$notes</p></article>",
                fragments={"links": links},
                status=entry["status"],
                fixed=entry["fixed_in"] or "not specified",
                notes=entry["notes"],
            )
        )
    return "".join(reports) or "<p>No matching upstream report.</p>"


def _cell(library: Library, cell: JsonObject, fixture: Fixture, upstream: list[JsonObject]) -> str:
    scenario, provider = _text(cell, "scenario"), _text(cell, "provider")
    observation = _object(cell.get("observation") or {})
    repeated = {
        f"{r['level']} {r['id']}: {r['status']}: {r['evidence']}"
        for r in _objects(cell, "requirements")
    }
    notes = [note for note in cast(list[str], cell["notes"]) if note not in repeated]
    notes.extend(f"shim: {note}" for note in cast(list[str], observation.get("notes") or []))
    truth = fixture.truth
    # The JSON summaries use the original validated documents, retaining all nested fields.
    reported = (
        _facts(
            {
                key: observation.get(key)
                for key in [
                    "outcome",
                    "finish",
                    "text",
                    "tool_calls",
                    "usage",
                    "stream",
                    "error",
                    "unsupported_reason",
                ]
            }
        )
        if observation
        else "<p>No observation was produced.</p>"
    )
    # Load-free conversion of the few typed truth records that contain mapping proxies.
    sent = _facts(
        {
            "finish": truth.finish,
            "raw_finish": truth.raw_finish,
            "text": truth.text,
            "tool_calls": [cast(JsonObject, dict(call.__dict__)) for call in truth.tool_calls],
            "usage": cast(
                JsonObject,
                {
                    **truth.usage.__dict__,
                    "alternatives": {k: dict(v) for k, v in truth.usage.alternatives.items()},
                },
            ),
            "stream_completed": truth.stream_completed,
            "error": cast(JsonObject, dict(truth.error.__dict__)) if truth.error else None,
        }
    )
    snippet = ""
    if library.manifest:
        snippet = _html(
            "<section><h2>Reproduce</h2><pre><code>$command</code></pre>"
            "<p>Plain-library snippet from the shim manifest.</p>"
            "<pre><code>$snippet</code></pre></section>",
            command=f"wiretruth serve {fixture.id}",
            snippet=library.manifest.providers.get(provider, "No snippet for this provider."),
        )
    return _template(
        "cell.html",
        fragments={
            "requirements": _table(
                ["Id", "Level", "Status", "Evidence"],
                (
                    [
                        _escaped(r["id"]),
                        _escaped(r["level"]),
                        _html(
                            '<span class="status grade $cls">$status</span>',
                            cls={
                                "SATISFIED": "pass",
                                "CONTRADICTED": "wrong",
                                "NOT_OBSERVABLE": "lossy",
                            }[_text(r, "status")],
                            status=r["status"],
                        ),
                        _escaped(r["evidence"]),
                    ]
                    for r in _objects(cell, "requirements")
                ),
            ),
            "notes": _html(
                '<h3>Notes</h3><ul class="notes">$items</ul>',
                fragments={"items": "".join(_html("<li>$note</li>", note=note) for note in notes)},
            )
            if notes
            else "",
            "sent": sent,
            "reported": reported,
            "wire": _html(
                "<details><summary>Wire excerpt</summary><pre>$wire</pre></details>",
                wire=_wire(fixture),
            ),
            "observation": _html(
                "<details><summary>Full observation JSON</summary><pre>$json</pre></details>",
                json=_json(cell["observation"]),
            ),
            "provenance": _provenance(fixture),
            "reproduce": snippet,
            "upstream": _upstream(upstream, library.name, scenario, provider),
            "history": _table(
                ["Version", "Grade"],
                (
                    [
                        _escaped(_version(doc)),
                        _grade(_cell_map(doc).get((scenario, provider))),
                    ]
                    for doc in library.versions
                ),
            ),
        },
        label=_label(cell),
        cls=_grade_class(_text(cell, "grade")),
        library=library.name,
        version=_version(library.versions[0]),
        scenario=scenario,
        provider=provider,
    )


def _scenario(
    scenario: Scenario, bug: BugClass, fixtures: dict[str, Fixture], libraries: list[Library]
) -> str:
    rows = []
    for provider in sorted(scenario.providers):
        fixture = fixtures.get(f"{provider}/{scenario.id}")
        rows.append(
            [
                _escaped(provider),
                _escaped(fixture.tier if fixture else "no fixture"),
                *[
                    _html(
                        '<a href="$href">$grade</a>',
                        fragments={"grade": _grade(cell)},
                        href="../" + _cell_path(library.name, scenario.id, provider),
                    )
                    if (cell := library.cells.get((scenario.id, provider)))
                    else _grade(None)
                    for library in libraries
                ],
            ]
        )
    return _template(
        "scenario.html",
        fragments={
            "requirements": _table(
                ["Level", "Id", "Check", "Requirement", "Providers"],
                (
                    [
                        _escaped(value)
                        for value in [
                            r.level,
                            r.id,
                            r.check,
                            r.text,
                            ", ".join(r.providers) if r.providers else "All",
                        ]
                    ]
                    for r in scenario.requirements
                ),
            ),
            "fixtures": _table(
                ["Provider", "Tier", *(library.name for library in libraries)], rows
            ),
        },
        id=scenario.id,
        title=scenario.title,
        summary=scenario.summary,
        bug_title=bug.title,
        description=bug.description,
        effect=bug.effect,
    )


def _page(title: str, content: str, prefix: str, description: str = TAGLINE) -> str:
    return _template(
        "base.html",
        fragments={"content": content},
        title=title,
        description=description,
        site=SITE_URL,
        prefix=prefix,
        repo=REPO_URL,
        upstream=UPSTREAM_URL,
    )


def _copy_static(source: Traversable, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    for entry in sorted(source.iterdir(), key=lambda entry: entry.name):
        path = destination / entry.name
        if entry.is_dir():
            _copy_static(entry, path)
        else:
            path.write_bytes(entry.read_bytes())


def build(root: Path, out: Path) -> int:
    """Rebuild a marked output directory and return the number of HTML pages."""
    for directory in [root / "results", root / "suite"]:
        if not directory.is_dir():
            raise SetupError(f"{directory}: no such directory")
    if out.is_symlink() or (out.exists() and not out.is_dir()):
        raise SetupError(f"{out}: output must be a directory, not a file or symlink")
    if out.exists() and any(out.iterdir()) and not (out / ".wiretruth-site").is_file():
        raise SetupError(
            f"{out}: non-empty output directory has no .wiretruth-site marker; "
            "refusing to remove it"
        )
    families, fixtures = load_suite(root)
    libraries = _libraries(root)
    classes = {bug.id: bug for bug in load_bug_classes(root / "suite" / "bug-classes.json")}
    upstream_path = root / "results" / "upstream.json"
    upstream = (
        cast(list[JsonObject], load_document("upstream", upstream_path))
        if upstream_path.is_file()
        else []
    )
    fixes = verified_fixes(libraries, upstream)
    bugs = _bugs(fixes)
    titles = {scenario.id: scenario.title for group in families.values() for scenario in group}
    replayed = next(
        (s for group in families.values() for s in group if s.id == REPLAY_SCENARIO), None
    )
    pages = {
        "index.html": _page(
            "Does your LLM SDK tell you the truth? · wiretruth",
            _index(families, fixtures, libraries, bugs),
            "",
        ),
        "fixed.html": _page(
            "Fixed upstream · wiretruth",
            _fixed(bugs, titles),
            "",
            f"{_fixed_summary(bugs)} that wiretruth reproduces before the upstream fix and "
            "verifies after it.",
        ),
    }
    pages["replay.html"] = _page(
        "A stream dies. What does your SDK say? · wiretruth",
        _replay(replayed, fixtures, libraries, fixes, upstream),
        "",
        "Watch a provider stream end without its finish signal, then see what each LLM SDK told "
        "its caller.",
    )
    pages["method.html"] = _page(
        "Method · wiretruth",
        _template(
            "method.html",
            fragments={
                "legend": _legend(),
                "rules": "".join(_html("<li>$rule</li>", rule=rule) for rule in RULES),
            },
            docs=f"{REPO_URL}/blob/main/docs",
            upstream=UPSTREAM_URL,
        ),
        "",
    )
    pairs: set[tuple[str, str]] = set()
    for scenarios in families.values():
        for scenario in scenarios:
            pages[f"scenarios/{scenario.id}.html"] = _page(
                f"{scenario.id} · wiretruth",
                _scenario(scenario, classes[scenario.bug_class], fixtures, libraries),
                "../",
                scenario.summary,
            )
            pairs.update((scenario.id, provider) for provider in scenario.providers)
    for library in libraries:
        for pair, cell in sorted(library.cells.items()):
            if pair not in pairs:
                continue
            fixture = fixtures.get(_text(cell, "fixture"))
            if fixture is None:
                raise SetupError(
                    f"results/{library.name}: {pair[0]} {pair[1]} uses fixture "
                    f"{_text(cell, 'fixture')}, which is not in suite/fixtures"
                )
            pages[_cell_path(library.name, *pair)] = _page(
                f"{_label(cell)} · {library.name} · {pair[0]} · {pair[1]}",
                _cell(library, cell, fixture, upstream),
                "../../../",
            )
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / ".wiretruth-site").write_text("wiretruth site\n", encoding="utf-8")
    for name, content in sorted(pages.items()):
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8", newline="\n")
    _copy_static(resources.files("wiretruth.site") / "static", out / "static")
    _copy_static(resources.files("wiretruth") / "schemas", out / "schemas")
    return len(pages)
