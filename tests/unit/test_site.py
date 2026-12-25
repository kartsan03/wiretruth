import json
import re
import shutil
from html import escape, unescape
from html.parser import HTMLParser
from pathlib import Path
from typing import cast
from urllib.parse import unquote, urlsplit

import pytest

from wiretruth.cli import main
from wiretruth.formats import JsonObject, load_fixture
from wiretruth.lint import SetupError
from wiretruth.site.build import (
    Fix,
    _bugs,
    _context,
    _evidence,
    _excerpt,
    _first_tested,
    _libraries,
    _steps,
    _told,
    _version_key,
    build,
    verified_fixes,
)

REPO = Path(__file__).resolve().parents[2]
RESULT = REPO / "results" / "any-llm" / "1.40.2.json"


class Page(HTMLParser):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.ids: set[str] = set()
        self.links: list[str] = []
        self.descriptions: list[str] = []
        self.feed(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for key, value in attrs:
            if value is None:
                continue
            if key == "id":
                assert value not in self.ids, f"duplicate id: {value}"
                self.ids.add(value)
            if key in {"href", "src"}:
                self.links.append(value)
            if key == "aria-describedby":
                self.descriptions.extend(value.split())


def _write(path: Path, document: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document), encoding="utf-8")


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("site")
    assert main(["site", "--root", str(REPO), "--out", str(out)]) == 0
    return out


@pytest.fixture
def root(tmp_path: Path) -> Path:
    shutil.copytree(REPO / "suite", tmp_path / "suite")
    _write(tmp_path / "results" / "any-llm" / "1.40.2.json", json.loads(RESULT.read_text()))
    return tmp_path


def _snapshot(out: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(out)): path.read_bytes() for path in out.rglob("*") if path.is_file()
    }


def test_real_build_pages_and_determinism(built: Path) -> None:
    expected = {"index.html", "fixed.html", "method.html", "replay.html"}
    for path in (REPO / "suite" / "scenarios").glob("*/*.json"):
        scenario = json.loads(path.read_text())
        expected.add(f"scenarios/{scenario['id']}.html")
    for directory in (REPO / "results").iterdir():
        if not directory.is_dir():
            continue
        latest = max(
            directory.glob("*.json"), key=lambda path: tuple(map(int, path.stem.split(".")))
        )
        for cell in json.loads(latest.read_text())["cells"]:
            expected.add(f"cells/{directory.name}/{cell['scenario']}/{cell['provider']}.html")
    assert {str(path.relative_to(built)) for path in built.rglob("*.html")} == expected
    before = _snapshot(built)
    assert build(REPO, built) == len(expected)
    assert _snapshot(built) == before
    assert all(
        str(REPO).encode() not in data for name, data in before.items() if name.endswith(".html")
    )
    for name in [
        "OFL.txt",
        "plus-jakarta-sans-latin-wght-normal.woff2",
        "plus-jakarta-sans-latin-ext-wght-normal.woff2",
    ]:
        assert (built / "static" / "fonts" / name).read_bytes() == (
            REPO / "src" / "wiretruth" / "site" / "static" / "fonts" / name
        ).read_bytes()
    schemas = {path.name for path in (REPO / "src" / "wiretruth" / "schemas").iterdir()}
    for name in schemas:
        assert (built / "schemas" / name).read_bytes() == (
            REPO / "src" / "wiretruth" / "schemas" / name
        ).read_bytes()
    assert {path.name for path in (built / "schemas").iterdir()} == schemas
    method = (built / "method.html").read_text()
    for page in ("disclosure.md", "faq.md"):
        assert f'href="https://github.com/kartsan03/wiretruth/blob/main/docs/{page}"' in method


def test_all_links_fragments_tooltips_and_css_urls_resolve(built: Path) -> None:
    pages = {path: Page(path.read_text()) for path in built.rglob("*.html")}

    def resolve(source: Path, url: str) -> None:
        parsed = urlsplit(url)
        if parsed.scheme in {"http", "https"}:
            return
        assert not parsed.scheme and not parsed.netloc and not parsed.path.startswith("/"), url
        target = (source.parent / unquote(parsed.path)).resolve() if parsed.path else source
        assert target.is_relative_to(built.resolve()), (source, url)
        assert target.is_file(), (source, url)
        if parsed.fragment:
            assert unquote(parsed.fragment) in pages[target].ids, (source, url)

    for path, page in pages.items():
        for url in page.links:
            resolve(path, url)
        assert set(page.descriptions) <= page.ids
    for path in built.rglob("*.css"):
        for url in re.findall(r"url\([\"']?([^\"')]+)[\"']?\)", path.read_text()):
            resolve(path, url)


def test_data_is_escaped(root: Path) -> None:
    payloads = ["<script>alert(1)</script>", '"><img src=x onerror=alert(1)>']
    path = root / "results" / "any-llm" / RESULT.name
    doc = json.loads(path.read_text())
    cell = next(
        cell for cell in doc["cells"] if cell["requirements"] and cell["observation"]["text"]
    )
    cell["observation"]["text"]["value"] = " ".join(payloads)
    cell["notes"] = payloads
    cell["observation"]["notes"] = payloads
    cell["requirements"][0]["evidence"] = " ".join(payloads)
    _write(path, doc)
    fixture = root / "suite" / "fixtures" / f"{cell['fixture']}.json"
    doc = json.loads(fixture.read_text())
    doc["truth"]["text"] = " ".join(payloads)
    doc["provenance"]["notes"] = " ".join(payloads)
    _write(fixture, doc)
    scenario = next((root / "suite" / "scenarios").glob("*/*.json"))
    doc = json.loads(scenario.read_text())
    doc["title"] = " ".join(payloads)
    _write(scenario, doc)
    manifest = json.loads(
        (REPO / "shims" / "python" / "any-llm" / "wiretruth-shim.json").read_text()
    )
    manifest["providers"][cell["provider"]] = " ".join(payloads)
    _write(root / "shims" / "python" / "any-llm" / "wiretruth-shim.json", manifest)
    entries = json.loads((REPO / "results" / "upstream.json").read_text())
    entry = entries[0]
    entry.update(
        library="any-llm",
        scenarios=[cell["scenario"]],
        providers=[cell["provider"]],
        notes=" ".join(payloads),
    )
    _write(root / "results" / "upstream.json", [entry])
    out = root / "_site"
    assert main(["site", "--root", str(root)]) == 0
    rendered = "\n".join(path.read_text() for path in out.rglob("*.html"))
    assert "<script>alert" not in rendered and "<img src=x" not in rendered
    for payload in payloads:
        assert escape(payload, quote=True) in rendered
    assert "shim: &lt;script&gt;" in rendered


def test_output_safety_and_marked_rebuild(
    root: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.chdir(root)
    assert main(["site", "--out", "."]) == 2
    assert "no .wiretruth-site marker" in capsys.readouterr().err
    assert (root / "suite").is_dir() and (root / "results").is_dir()
    out = root / "_site"
    out.mkdir()
    keep = out / "keep.txt"
    keep.write_text("keep")
    assert main(["site"]) == 2
    assert keep.read_text() == "keep"
    (out / ".wiretruth-site").touch()
    assert main(["site"]) == 0
    assert not keep.exists()
    assert (out / ".wiretruth-site").is_file()
    capsys.readouterr()
    count = len(list(out.rglob("*.html")))
    assert main(["site"]) == 0
    assert capsys.readouterr().out == f"wiretruth site: {count} pages in _site\n"


@pytest.mark.parametrize("missing", ["results", "suite"])
def test_missing_input_exits_2(
    tmp_path: Path, missing: str, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / ({"results", "suite"} - {missing}).pop()).mkdir()
    assert main(["site", "--root", str(tmp_path)]) == 2
    assert f"{missing}: no such directory" in capsys.readouterr().err
    assert not (tmp_path / "_site").exists()


@pytest.mark.parametrize(
    "newer,older",
    [
        ("1.10.0", "1.9.0"),
        ("2.0", "1.99"),
        ("1.10", "1.9a"),
        ("1.0.0", "1.0.0rc1"),
        ("7.0.153", "7.0.153-rc.1"),
        ("1.0.0rc2", "1.0.0rc1"),
    ],
)
def test_version_order(newer: str, older: str) -> None:
    assert _version_key(newer) > _version_key(older)


def test_current_history_missing_and_retired_cells(root: Path) -> None:
    directory = root / "results" / "any-llm"
    (directory / RESULT.name).unlink()
    old = json.loads(RESULT.read_text())
    old["library"]["version"] = "1.9.0"
    old["suite_version"] = "0.9.0"
    old["run"]["at"] = "2020-01-01T00:00:00Z"
    old["cells"].pop(1)
    _write(directory / "1.9.0.json", old)
    new = json.loads(RESULT.read_text())
    new["library"]["version"] = "1.10.0"
    new["suite_version"] = "0.10.0"
    new["run"]["at"] = "2021-02-03T00:00:00Z"
    missing = new["cells"].pop(0)
    new["cells"].append({**missing, "scenario": "errors.retired-example"})
    _write(directory / "1.10.0.json", new)
    out = root / "_site"
    build(root, out)
    index = (out / "index.html").read_text()
    assert "any-llm 1.10.0" in index and "any-llm 1.9.0" not in index
    assert "Suite" not in index and "Updated 2021-02-03" in index
    assert "errors.retired-example" not in index
    assert not (out / "cells" / "any-llm" / "errors.retired-example").exists()
    assert f'id="any-llm/{missing["scenario"]}/{missing["provider"]}"' in index
    assert '<span class="sr-only">not covered</span>' in index
    cell = new["cells"][0]
    page = (out / "cells" / "any-llm" / cell["scenario"] / f"{cell['provider']}.html").read_text()
    history = page.split("<h2>History</h2>")[1]
    assert history.index("1.10.0") < history.index("1.9.0")
    assert "not covered" in history
    assert "<h2>Reproduce</h2>" not in page


def _entry(**changes: object) -> dict[str, object]:
    return {
        "library": "any-llm",
        "scenarios": ["finish.unknown-value"],
        "providers": ["openai-chat"],
        "issue": "https://github.com/example/library/issues/1",
        "pr": "https://github.com/example/library/pull/2",
        "status": "released",
        "fixed_in": "1.38.0",
        "opened": "2026-10-12",
        "found_by": "wiretruth",
        "notes": "",
        **changes,
    }


def _fixes(root: Path, grades: list[str], **changes: object) -> list[Fix]:
    """Write one results file per grade (1.37.0, 1.38.0, …) and return the verified fixes."""
    document = json.loads(RESULT.read_text())
    cell = next(
        cell
        for cell in document["cells"]
        if (cell["scenario"], cell["provider"]) == ("finish.unknown-value", "openai-chat")
    )
    shutil.rmtree(root / "results")
    for minor, grade in enumerate(grades, 37):
        document["library"]["version"] = f"1.{minor}.0"
        document["run"]["packages"] = {"any-llm-sdk": f"1.{minor}.0", "helper": f"2.{minor}.0"}
        cell["grade"] = grade
        _write(root / "results" / "any-llm" / f"1.{minor}.0.json", document)
    return verified_fixes(_libraries(root), [_entry(**changes)])  # type: ignore[list-item]


@pytest.mark.parametrize(
    "fixed_in",
    [
        "1.38.0",
        "1.37.1",
        "v1.38.0",
        "1.38.0 (also 1.36.5)",
        "1.38.0-beta.1",
        "helper 2.38.0",
        "helper 2.38.0-beta.1",
        "x 9.0 (helper 2.37.4)",
    ],
)
def test_a_fix_is_verified_when_its_release_arrives_with_the_better_grade(
    root: Path, fixed_in: str
) -> None:
    [fix] = _fixes(root, ["WRONG", "PASS", "PASS"], fixed_in=fixed_in)
    assert fix[2:4] == ("finish.unknown-value", "openai-chat")
    assert [doc["library"]["version"] for doc in (fix.before, fix.after)] == ["1.37.0", "1.38.0"]  # type: ignore[index, call-overload]


@pytest.mark.parametrize(
    ("grades", "changes"),
    [
        (["WRONG", "PASS"], {"status": "fix-merged"}),
        (["WRONG", "PASS"], {"fixed_in": "1.37.0"}),  # already installed: something else changed
        (["WRONG", "PASS"], {"fixed_in": "1.39.0"}),  # not installed yet
        (["WRONG", "PASS"], {"fixed_in": "Helper 2.38.0"}),  # a server, not an installed package
        (["WRONG", "WRONG", "PASS"], {}),  # the fix arrived, the grade changed a run later
        (["WRONG", "CRASH"], {}),
        (["LOSSY", "WRONG"], {}),
        (["UNSUPPORTED", "PASS"], {}),
        (["WRONG", "PASS"], {"providers": ["gemini-missing"]}),
        (["WRONG", "PASS"], {"library": "missing"}),
    ],
)
def test_other_grade_changes_are_not_verified_fixes(
    root: Path, grades: list[str], changes: dict[str, object]
) -> None:
    assert _fixes(root, grades, **changes) == []


@pytest.mark.parametrize("change", ["fixture", "requirements"])
def test_a_cell_graded_against_something_else_is_not_a_verified_fix(
    root: Path, change: str
) -> None:
    _fixes(root, ["WRONG", "PASS"])
    path = root / "results" / "any-llm" / "1.37.0.json"
    document = json.loads(path.read_text())
    for cell in document["cells"]:
        if change == "fixture":
            cell["fixture"] += "@2026-01-01"
        else:
            cell["requirements"] = cell["requirements"][1:]
    _write(path, document)
    assert verified_fixes(_libraries(root), [_entry()]) == []  # type: ignore[list-item]


def test_a_fix_for_a_retired_scenario_is_listed_without_a_link(root: Path, tmp_path: Path) -> None:
    _fixes(root, ["WRONG", "PASS"])
    entry = _entry()
    del entry["found_by"]
    _write(root / "results" / "upstream.json", [entry])
    (root / "suite" / "scenarios" / "finish" / "unknown-value.json").unlink()
    for path in (root / "suite" / "fixtures").glob("*/finish.unknown-value.json"):
        path.unlink()
    build(root, tmp_path / "out")
    page = (tmp_path / "out" / "fixed.html").read_text()
    assert "<code>finish.unknown-value</code>" in page
    assert "scenarios/finish.unknown-value.html" not in page
    assert (
        "not stated" in page and "reported 0 of them; other people had already reported 0" in page
    )


def test_fixed_page_rows(root: Path, tmp_path: Path) -> None:
    _fixes(root, ["WRONG", "LOSSY", "PASS"])
    path = root / "results" / "any-llm" / "1.39.0.json"
    document = json.loads(path.read_text())
    document["run"]["at"] = "2030-02-03T00:00:00Z"
    _write(path, document)
    other = {"issue": "https://github.com/example/library/issues/9", "found_by": "others"}
    silent = {"issue": None, "pr": None, "found_by": "others", "fixed_in": "1.39.0"}
    entries = [_entry(), _entry(**other, fixed_in="1.39.0"), _entry(**silent)]
    _write(root / "results" / "upstream.json", entries)
    build(root, tmp_path / "out")
    page = (tmp_path / "out" / "fixed.html").read_text()
    text = " ".join(re.sub(r"<[^>]+>", " ", page).split())
    assert "3 bugs in 1 SDK reproduce" in text and "across 1 cell." in text
    assert "wiretruth reported 1 of them; other people had already reported 2." in text
    newer = "1.38.0 ~ LOSSY → 1.39.0 ✓ PASS openai-chat 2030-02-03 others Issue PR #2"
    older = "1.37.0 ✗ WRONG → 1.38.0 ~ LOSSY openai-chat"
    assert text.index(newer) < text.index(older)
    assert text.index(older) < text.index("wiretruth Issue PR #2")


SDK_NAMES = {
    "any-llm": "any-llm",
    "litellm": "LiteLLM",
    "openai-python": "OpenAI",
    "pydantic-ai": "pydantic-ai",
    "tanstack-ai": "TanStack AI",
    "vercel-ai": "Vercel AI SDK",
}


def _committed_grade(library: str, version: str, scenario: str, provider: str) -> str:
    document = json.loads((REPO / "results" / library / f"{version}.json").read_text())
    [grade] = [
        cell["grade"]
        for cell in document["cells"]
        if (cell["scenario"], cell["provider"]) == (scenario, provider)
    ]
    return str(grade)


def _committed_bugs() -> dict[tuple[str, str], list[Fix]]:
    entries = json.loads((REPO / "results" / "upstream.json").read_text())
    return _bugs(verified_fixes(_libraries(REPO), entries))


def test_readme_claims_only_verified_fixes(built: Path) -> None:
    """A weekly run may verify another fix before the prose mentions it, so only overclaims fail."""
    bugs = _committed_bugs()
    libraries = {library for library, _ in bugs}
    reported = sum(fixes[0].entry.get("found_by") == "wiretruth" for fixes in bugs.values())
    [claim] = re.findall(
        r"\[(\d+) bugs in (\d+) SDKs\]\([^)]+fixed\.html\) \((.+?)\).+?wiretruth reported (\d+) of",
        (REPO / "README.md").read_text(),
        re.DOTALL,
    )
    names = " ".join(claim[2].split())
    named = {library for library, name in SDK_NAMES.items() if name in names}
    assert int(claim[0]) <= len(bugs) and int(claim[3]) <= reported
    assert len(named) == int(claim[1]) and named <= libraries
    assert (built / "fixed.html").read_text().count("<tr>") == len(bugs) + 1
    assert f"{len(bugs)} bugs in {len(libraries)} SDKs" in (built / "index.html").read_text()


def test_validation_page_rows_match_verified_fixes() -> None:
    bugs = _committed_bugs()
    table = (REPO / "docs" / "validation.md").read_text().split("## Reproduction fixtures")[0]
    rows = [line for line in table.splitlines() if line.startswith("| ")][1:]
    assert rows
    for row in rows:
        bug, found_by, cells, before, after, files = row.strip("| ").split(" | ")
        issue = re.search(r"https://\S+/issues/\d+", bug)
        library = re.search(r"\.\./results/([\w-]+)/", files)
        assert issue and library, row
        fixes = bugs[library[1], issue[0]]
        assert (found_by == "wiretruth") == (fixes[0].entry.get("found_by") == "wiretruth"), row
        listed = set()
        for part in cells.split("; "):
            scenarios, providers = (re.findall(r"`([^`]+)`", side) for side in part.split(": "))
            listed |= {(scenario, provider) for scenario in scenarios for provider in providers}
        assert listed <= {(fix.scenario, fix.provider) for fix in fixes}, row
        step = r"(\d+\.\d+\.\d+)(?: \([^)]*\))? → ([A-Z]+)"
        exceptions = {
            provider: (version, grade)
            for provider, version, grade in re.findall(rf"`([\w-]+)`: {step}", after)
        }
        [old], new = re.findall(step, before), re.findall(step, after)[0]
        for scenario, provider in listed:
            for version, grade in (old, exceptions.get(provider, new)):
                assert _committed_grade(library[1], version, scenario, provider) == grade, row


def test_preview_image_source_matches_the_results() -> None:
    source = (REPO / "docs" / "img" / "social.html").read_text()
    text = re.sub(r"<[^>]+>", " ", source)
    libraries = {name: library for library, name in SDK_NAMES.items()}
    step = r"(\d+\.\d+\.\d+)\s+\S (PASS|LOSSY|WRONG)"
    rows = re.findall(rf"(\S[^\n]*?)\s+{step}\s+→\s+{step}", text)
    assert len(rows) == source.count("<tr>") == 5
    for name, before, was, after, now in rows:
        for version, grade in ((before, was), (after, now)):
            cell = libraries[name.strip()], version, "stream.missing-finish", "gemini"
            assert _committed_grade(*cell) == grade, name


def test_a_site_without_verified_fixes_says_so(root: Path, tmp_path: Path) -> None:
    build(root, tmp_path / "out")
    assert "no verified fix yet" in (tmp_path / "out" / "fixed.html").read_text()
    assert "fixed upstream</a>" not in (tmp_path / "out" / "index.html").read_text()


def _missing_finish_fixtures() -> list[Path]:
    return sorted((REPO / "suite" / "fixtures").glob("*/stream.missing-finish.json"))


def test_replay_counts_match_the_results_files(built: Path) -> None:
    counts = []
    for newest in (False, True):
        missed = supported = 0
        for directory in filter(Path.is_dir, (REPO / "results").iterdir()):
            files = sorted(
                directory.glob("*.json"), key=lambda p: tuple(map(int, p.stem.split(".")))
            )
            for cell in json.loads(files[-1 if newest else 0].read_text())["cells"]:
                if cell["scenario"] == "stream.missing-finish" and cell["grade"] != "UNSUPPORTED":
                    supported += 1
                    missed += cell["grade"] != "PASS"
        counts.append(f"{missed} of {supported}")
    page = " ".join((built / "replay.html").read_text().split())
    assert f"first versions tested, {counts[0]} SDK and API pairs" in page
    assert f"On the newest, {counts[1]}." in page


@pytest.mark.parametrize("path", _missing_finish_fixtures(), ids=lambda path: path.parent.name)
def test_replay_steps_rebuild_the_graded_text(path: Path, built: Path) -> None:
    fixture = load_fixture(path)
    steps = _steps(fixture)
    assert tuple(event for event, _ in steps) == fixture.exchanges[0].body.parts
    assert "".join(text for _, text in steps) == fixture.truth.text
    for event, text in filter(lambda step: step[1], steps):
        shown = re.search(rf":\s*{re.escape(json.dumps(text))}", _excerpt(event, text))
        assert shown and shown.start() <= 23

    section = (built / "replay.html").read_text().split(f'<section id="{fixture.provider}"')[1]
    section = section.split("</section>")[0]
    assert fixture.derived_from is not None
    source = load_fixture(REPO / "suite" / "fixtures" / f"{fixture.derived_from.fixture}.json")
    assert section.count("<del>") == len(source.exchanges[0].body.parts) - len(steps) > 0
    cut = [unescape(event) for event in re.findall(r"<del><code>(.*?)</code></del>", section)]
    assert source.truth.raw_finish
    value = re.escape(json.dumps(source.truth.raw_finish))
    assert any(
        (found := re.search(rf":\s*{value}", event)) and found.start() <= 23 for event in cut
    )


def _observed(grade: str = "PASS", **observation: object) -> JsonObject:
    blank = {"outcome": "returned", "error": None}
    blank |= {"finish": {"value": None}, "stream": {"completed": None}}
    return cast(JsonObject, {"grade": grade, "observation": blank | observation})


@pytest.mark.parametrize(
    ("cell", "told"),
    [
        (_observed("UNSUPPORTED", outcome="unsupported"), "Doesn't support this API."),
        (
            _observed(outcome="raised", error={"type": "a.b.<Broken>"}),
            "Raised <code>&lt;Broken&gt;</code>.",
        ),
        (_observed(error={"type": "cut"}), "Reported the error <code>cut</code>."),
        (
            _observed(
                "WRONG",
                error={"type": "cut"},
                finish={"value": "stop"},
                stream={"completed": True},
            ),
            "Reported the error <code>cut</code>, but also finish reason <code>stop</code>.",
        ),
        (
            _observed("WRONG", error={"type": "cut"}, stream={"completed": True}),
            "Reported the error <code>cut</code>, but also a complete stream.",
        ),
        (
            _observed(finish={"value": "none"}, stream={"completed": False}),
            "Lets the caller see that the stream is incomplete.",
        ),
        (
            _observed("WRONG", finish={"value": "stop"}, stream={"completed": False}),
            "Reported finish reason <code>stop</code>, but also an incomplete stream.",
        ),
        (_observed(finish={"value": "stop"}), "Reported finish reason <code>stop</code>."),
        (
            _observed(finish={"value": "stop"}, stream={"completed": True}),
            "Reported a complete stream with finish reason <code>stop</code>.",
        ),
        (_observed(stream={"completed": True}), "Reported a complete stream."),
        (_observed(), "Ended normally, with no finish reason and no error."),
        ({"grade": "HANG", "observation": None, "notes": ["<no> answer"]}, "&lt;no&gt; answer"),
    ],
)
def test_replay_says_what_the_caller_learned(cell: JsonObject, told: str) -> None:
    assert _told(cell) == told


@pytest.mark.parametrize(
    ("grade", "requirements", "credited"),
    [("PASS", True, True), ("WRONG", True, False), ("HANG", False, False)],
)
def test_replay_after_a_regression(
    root: Path, tmp_path: Path, grade: str, requirements: bool, credited: bool
) -> None:
    shutil.copy(REPO / "results" / "upstream.json", root / "results" / "upstream.json")
    for version in ("7.0.142", "7.1.16"):
        document = json.loads((REPO / "results" / "vercel-ai" / f"{version}.json").read_text())
        for cell in document["cells"]:
            if (cell["scenario"], cell["provider"]) != ("stream.missing-finish", "gemini"):
                continue
            assert cell["grade"] == ("WRONG" if version == "7.0.142" else "PASS")
            if version == "7.1.16":
                cell["grade"] = grade
                if not requirements:
                    cell |= {"requirements": [], "observation": None, "notes": ["no answer"]}
        _write(root / "results" / "vercel-ai" / f"{version}.json", document)
    build(root, tmp_path / "out")
    page = (tmp_path / "out" / "replay.html").read_text()
    section = page.split('<section id="gemini"')[1].split("</section>")[0]
    row = section.split("<tr>")[-1]
    assert "vercel-ai" in row
    first, newest = row.split('<p class="told">')[1:]
    assert "7.0.142" in first and "WRONG" in first
    assert "7.1.16" in newest and grade in newest
    assert ("Fixed upstream in" in newest) is credited


def test_first_tested_skips_runs_graded_on_other_requirements(root: Path) -> None:
    path = root / "results" / "any-llm" / "1.40.2.json"
    document = json.loads(path.read_text())
    pair = "stream.missing-finish", "gemini"
    for version, extra in (("1.0.0", True), ("1.20.0", False)):
        document["library"]["version"] = version
        [cell] = [c for c in document["cells"] if (c["scenario"], c["provider"]) == pair]
        kept = cell["requirements"]
        if extra:
            cell["requirements"] = [*kept, {**kept[0], "id": "retired-requirement"}]
        _write(path.with_name(f"{version}.json"), document)
        cell["requirements"] = kept
    [library] = _libraries(root)
    assert len(library.versions) == 3
    first = _first_tested(library, pair)
    assert first is library.versions[1]
    assert _first_tested(library, ("stream.missing-finish", "no-such-api")) is None


def test_replay_shows_a_fix_and_the_documented_rest() -> None:
    pair = "stream.missing-finish", "gemini"

    def results(grade: str) -> JsonObject:
        cell = {"scenario": pair[0], "provider": pair[1], "grade": grade}
        return cast(JsonObject, {"cells": [cell]})

    entry = {"library": "sdk", "scenarios": [pair[0]], "providers": [pair[1]], "issue": None}
    fixed = cast(JsonObject, {**entry, "status": "released", "pr": "https://example.org/pull/1"})
    rest = cast(
        JsonObject, {**entry, "status": "documented-behavior", "pr": "https://example.org/pull/2"}
    )
    fix = Fix("sdk", fixed, *pair, results("WRONG"), results("LOSSY"))
    lossy, passing = cast(JsonObject, {"grade": "LOSSY"}), cast(JsonObject, {"grade": "PASS"})
    both = _context("sdk", pair, lossy, [fix], [fixed, rest])
    assert "Fixed upstream in" in both and "#1</a>" in both
    assert "document this as intended" in both and "#2</a>" in both
    assert "document this as intended" not in _context("sdk", pair, passing, [fix], [fixed, rest])


def test_replay_notes_documented_behavior_only_where_a_cell_does_not_pass(built: Path) -> None:
    documented = {
        (entry["library"], provider)
        for entry in json.loads((REPO / "results" / "upstream.json").read_text())
        if entry["status"] == "documented-behavior"
        and "stream.missing-finish" in entry["scenarios"]
        for provider in entry["providers"]
    }
    page = (built / "replay.html").read_text()
    noted = set()
    for section in page.split('<section id="')[1:]:
        for row in section.split("</section>")[0].split("<tr>")[2:]:
            newest = row.split('<p class="told">')[-1]
            if "document this as intended" in newest:
                assert "PASS" not in newest and 'href="https://github.com/' in newest
                library = re.sub(r"<[^>]+>", " ", row).split()[0]
                noted.add((library, section.split('"')[0]))
            assert "document this as intended" not in row.removesuffix(newest)
    assert noted == {
        (library, provider)
        for library, provider in documented
        if _newest_replayed_grade(library, provider) not in {"PASS", "UNSUPPORTED"}
    }


def _newest_replayed_grade(library: str, provider: str) -> str:
    files = (REPO / "results" / library).glob("*.json")
    newest = max(files, key=lambda path: tuple(map(int, path.stem.split("."))))
    return _committed_grade(library, newest.stem, "stream.missing-finish", provider)


def test_a_suite_without_the_replayed_stream_says_so(root: Path, tmp_path: Path) -> None:
    for path in (root / "suite").rglob("*missing-finish.json"):
        path.unlink()
    result = root / "results" / "any-llm" / "1.40.2.json"
    document = json.loads(result.read_text())
    document["cells"] = [c for c in document["cells"] if c["scenario"] != "stream.missing-finish"]
    _write(result, document)
    build(root, tmp_path / "out")
    page = tmp_path / "out" / "replay.html"
    assert "no stream to replay" in page.read_text() and "0 of 0" not in page.read_text()
    links = [link for link in Page(page.read_text()).links if "://" not in link]
    assert all((page.parent / link).is_file() for link in links), links


def test_pages_have_a_description_and_an_existing_preview_image(built: Path) -> None:
    for path in built.rglob("*.html"):
        page = path.read_text()
        assert re.search(r'<meta name="description" content="[^"]+">', page), path
        [image] = re.findall(r'<meta property="og:image" content="([^"]+)">', page)
        name = image.removeprefix("https://kartsan03.github.io/wiretruth/")
        assert (built / name).is_file(), image


def test_tooltip_uses_first_applicable_must_evidence() -> None:
    from wiretruth.formats import JsonObject

    cell: JsonObject = {
        "grade": "WRONG",
        "notes": ["other note"],
        "observation": None,
        "requirements": [
            {"level": "SHOULD", "status": "CONTRADICTED", "evidence": "should"},
            {"level": "MUST", "status": "NOT_OBSERVABLE", "evidence": "lossy"},
            {"level": "MUST", "status": "CONTRADICTED", "evidence": "wrong"},
        ],
    }
    assert _evidence(cell) == "wrong"
    cell["grade"] = "LOSSY"
    assert _evidence(cell) == "lossy"
    cell["grade"] = "CRASH"
    assert _evidence(cell) == "other note"
    cell["grade"] = "UNSUPPORTED"
    cell["observation"] = {"unsupported_reason": "reason"}
    assert _evidence(cell) == "reason"
    cell["grade"] = "PASS"
    assert _evidence(cell) == "Every MUST requirement is satisfied."


def test_summary_uses_applicable_cells_and_complete_header_counts(root: Path) -> None:
    path = root / "results" / "any-llm" / RESULT.name
    doc = json.loads(path.read_text())
    doc["cells"] = doc["cells"][:4]
    for cell, grade in zip(doc["cells"], ["PASS", "PASS", "WRONG", "UNSUPPORTED"], strict=True):
        cell["grade"] = grade
    _write(path, doc)
    build(root, root / "_site")
    index = (root / "_site" / "index.html").read_text()
    summary = re.search(r'<article class="meter">(.*?)</article>', index, re.S)
    assert summary is not None
    text = unescape(summary[1])
    assert "<strong data-ui-number>2</strong> <span>of 3 pass</span>" in text
    assert "1 unsupported" in text
    pairs = sum(
        len(json.loads(path.read_text())["providers"])
        for path in (root / "suite" / "scenarios").glob("*/*.json")
    )
    assert f"{pairs - 4} not covered" in text
    assert re.findall(r'class="segment (\S+)"', text) == ["pass", "wrong"]
    assert re.findall(r'class="grade-pill (\S+)"', text) == ["pass", "wrong"]
    header = re.search(r'id="library-any-llm".*?<small>(.*?)</small>', index, re.S)
    assert header is not None
    assert header[1] == "2 ✓ · 1 ✗ · 1 \u2013"


def test_matrix_groups_providers_by_scenario(built: Path) -> None:
    index = (built / "index.html").read_text()
    matrix = index.split('<table class="matrix">')[1].split("</table>")[0]
    groups = re.split(r'<tr class="scenario"', matrix)[1:]
    scenarios = {
        json.loads(path.read_text())["id"]: json.loads(path.read_text())
        for path in (REPO / "suite" / "scenarios").glob("*/*.json")
    }
    assert len(groups) == len(scenarios)
    libraries = [path for path in (REPO / "results").iterdir() if path.is_dir()]
    for group in groups:
        scenario_id = re.search(r'data-scenario="([^"]+)"', group)
        assert scenario_id is not None
        scenario = scenarios[scenario_id[1]]
        heading, *providers = re.findall(r"(.*?)</tr>", group, re.S)
        assert f"<code>{scenario['id']}</code>" in heading
        assert escape(scenario["title"], quote=True) in heading
        assert f'colspan="{len(libraries) + 1}"' in heading
        providers = [row for row in providers if 'class="matrix-row"' in row]
        assert len(providers) == len(scenario["providers"])
        for row, provider in zip(providers, sorted(scenario["providers"]), strict=True):
            assert f'data-provider="{provider}"' in row
            first_cell = re.search(r'<th scope="row" class="short">(.*?)</th>', row, re.S)
            assert first_cell is not None
            assert provider in first_cell[1] and scenario["id"] not in first_cell[1]


def test_requirement_notes_are_filtered_exactly(root: Path) -> None:
    path = root / "results" / "any-llm" / RESULT.name
    doc = json.loads(path.read_text())
    keep, omit = doc["cells"][:2]
    for cell in [keep, omit]:
        requirement = cell["requirements"][0]
        duplicate = (
            f"{requirement['level']} {requirement['id']}: "
            f"{requirement['status']}: {requirement['evidence']}"
        )
        cell["notes"] = [duplicate]
        cell["observation"]["notes"] = []
    evidence = keep["requirements"][0]["evidence"]
    keep["notes"].extend([evidence, keep["notes"][0] + " "])
    keep["observation"]["notes"] = [evidence]
    _write(path, doc)
    build(root, root / "_site")
    pages = [
        (
            root / "_site" / "cells" / "any-llm" / cell["scenario"] / f"{cell['provider']}.html"
        ).read_text()
        for cell in [keep, omit]
    ]
    notes = re.search(r'<h3>Notes</h3><ul class="notes">(.*?)</ul>', pages[0], re.S)
    assert notes is not None
    assert re.findall(r"<li>(.*?)</li>", unescape(notes[1]), re.S) == [
        evidence,
        keep["notes"][0] + " ",
        f"shim: {evidence}",
    ]
    assert "<h3>Notes</h3>" not in pages[1]


def test_grade_status_and_fact_rendering(built: Path) -> None:
    cell = (built / "cells" / "any-llm" / "truncation.text" / "openai-responses.html").read_text()
    assert '<dt>Text</dt><dd><div class="plain-value">' in cell
    assert '<dt>Text</dt><dd><dl class="facts">' in cell
    assert "<dt>Usage</dt><dd><pre>" in cell
    assert '<td class="short num">1.40.2</td>' in cell
    assert '<td class="short"><span class="grade pass">✓ PASS</span></td>' in cell
    assert "Back to results</a>" in cell
    assert ">GitHub</a>" in cell
    rendered = "\n".join(path.read_text() for path in (built / "cells").rglob("*.html"))
    assert '<dt>Message</dt><dd><div class="plain-value">' in rendered
    assert '<dt>Unsupported reason</dt><dd><div class="plain-value">' in rendered
    for status, grade in [
        ("SATISFIED", "pass"),
        ("CONTRADICTED", "wrong"),
        ("NOT_OBSERVABLE", "lossy"),
    ]:
        assert f'<span class="status grade {grade}">{status}</span>' in rendered


def test_a_cell_whose_fixture_is_gone_is_a_setup_error(root: Path) -> None:
    (root / "suite" / "fixtures" / "openai-chat" / "truncation.text.json").unlink()
    with pytest.raises(
        SetupError, match=re.escape("openai-chat/truncation.text, which is not in suite/fixtures")
    ):
        build(root, root / "_site")
    assert not (root / "_site").exists()


def test_all_recordings_show_their_text(built: Path) -> None:
    for path in built.rglob("*.html"):
        page = path.read_text()
        for text in ("older prompts", "Not shown on this site", "Details on the cell page"):
            assert text not in page, path
    fixture = load_fixture(REPO / "suite/fixtures/openai-chat/truncation.text.json")
    assert fixture.truth.text
    page = (built / "cells/any-llm/truncation.text/openai-chat.html").read_text()
    assert escape(fixture.truth.text, quote=True) in page


def test_wire_excerpt_keeps_the_provider_key_order(built: Path) -> None:
    fixture = json.loads(
        (REPO / "suite" / "fixtures" / "openai-responses" / "truncation.text.json").read_text()
    )
    body = fixture["exchanges"][-1]["response"]["body"]["json"]
    assert list(body) != sorted(body)
    page = (built / "cells" / "any-llm" / "truncation.text" / "openai-responses.html").read_text()
    assert escape(json.dumps(body, ensure_ascii=False, indent=2), quote=True) in page
