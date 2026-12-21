import json
from urllib.error import HTTPError

import pytest

from wiretruth import upstream
from wiretruth.results import SavedResults
from wiretruth.runner import ExpectedGrade
from wiretruth.upstream import assess, item_state, passing_since, report, short_name

ISSUE = "https://github.com/o/r/issues/1"
PULL = "https://github.com/o/r/pull/2"
CELL = ("stream.utf8", "gemini")
OTHER = ("stream.utf8", "ollama")
RED = "`stream.utf8` over `gemini` WRONG"


def saved(version, grade, cell=CELL, **more):
    grades = {cell: grade} | ({OTHER: more["other"]} if more else {})
    return SavedResults(
        "sample", version, {}, {key: ExpectedGrade(value, {}) for key, value in grades.items()}
    )


def entry(status="reported", *, pr=None, issue=ISSUE, library="sample", providers=(CELL[1],)):
    return {
        "library": library,
        "scenarios": [CELL[0]],
        "providers": list(providers),
        "issue": issue,
        "pr": pr,
        "status": status,
        "fixed_in": "2" if status == "released" else None,
        "opened": "2026-01-01",
        "notes": "A note.",
    }


@pytest.mark.parametrize(
    ("document", "state"),
    [
        ({"state": "open"}, "open"),
        ({"state": "open", "state_reason": "reopened"}, "open"),
        ({"state": "closed", "state_reason": "not_planned"}, "closed as not planned"),
        ({"state": "closed", "state_reason": "completed"}, "closed as completed"),
        ({"state": "closed", "state_reason": None}, "closed as completed"),
        ({"state": "open", "pull_request": {"merged_at": None}}, "open"),
        ({"state": "closed", "pull_request": {"merged_at": None}}, "closed"),
        ({"state": "closed", "pull_request": {"merged_at": "2026-01-01T00:00:00Z"}}, "merged"),
    ],
)
def test_item_state(document, state):
    requested = []

    def get(url):
        requested.append(url)
        return document

    assert item_state(PULL, get) == state
    assert requested == ["https://api.github.com/repos/o/r/issues/2"]


@pytest.mark.parametrize("suffix", ["", "/", "#issuecomment-3", "/files", "?tab=files#diff-1"])
def test_links_into_an_item_name_the_item(suffix):
    assert short_name(PULL + suffix) == "o/r#2"
    assert item_state(PULL + suffix, lambda url: {"state": "open"}) == "open"


@pytest.mark.parametrize("state", ["closed as not planned", "closed as completed"])
def test_a_closed_issue_with_a_failing_cell_is_not_a_fix(state):
    finding = assess(entry(), [saved("1", "WRONG")], {ISSUE: state})
    assert f"o/r#1 is {state}, but not every cell passes in 1: {RED}" in finding
    assert "don't set `fixed_in`" in finding


def test_a_merged_pull_request_with_a_failing_cell_is_not_a_fix():
    history, states = [saved("1", "WRONG")], {ISSUE: "open", PULL: "merged"}
    assert "o/r#2 is merged, but not every cell passes" in assess(entry(pr=PULL), history, states)


def test_a_merged_fix_is_listed_until_someone_checks_the_release():
    history, states = [saved("1", "WRONG")], {ISSUE: "closed as completed", PULL: "merged"}
    finding = assess(entry("fix-merged", pr=PULL), history, states)
    assert f"o/r#2 is merged, but not every cell passes in 1: {RED}" in finding
    assert "Check whether that release has the fix" in finding
    # The issue was closed, but nothing shows that the pull request was merged.
    finding = assess(entry("fix-merged", pr=PULL), history, {ISSUE: "closed as completed"})
    assert "don't set `fixed_in`" in finding


@pytest.mark.parametrize("state", ["open", "closed as completed"])
def test_passing_cells_are_found_without_a_linked_fix(state):
    history = [saved("1", "WRONG"), saved("2", "PASS"), saved("3", "PASS")]
    finding = assess(entry(), history, {ISSUE: state})
    assert f"every cell passes since 2 ({RED} in 1)" in finding
    assert "Rule out a changed scenario or shim" in finding


def test_an_open_report_with_a_failing_cell_needs_nothing():
    assert assess(entry(), [saved("1", "WRONG")], {ISSUE: "open"}) is None


def test_a_missing_cell_is_not_a_pass():
    both = entry(providers=[CELL[1], OTHER[1]])
    assert assess(both, [saved("1", "PASS")], {ISSUE: "open"}) is None
    finding = assess(both, [saved("1", "PASS")], {ISSUE: "closed as completed"})
    assert "not every cell passes in 1: `stream.utf8` over `ollama` missing" in finding
    finding = assess(both, [saved("1", "PASS"), saved("2", "PASS", other="PASS")], {ISSUE: "open"})
    assert "every cell passes since 2 (`stream.utf8` over `ollama` missing in 1)" in finding


@pytest.mark.parametrize(
    ("grade", "explained", "flagged"),
    [
        ("WRONG", set(), True),
        ("CRASH", {OTHER}, True),
        ("WRONG", {CELL}, False),
        ("LOSSY", set(), False),
        ("UNSUPPORTED", set(), False),
        ("HARNESS", set(), False),
        ("PASS", set(), False),
    ],
)
def test_a_released_fix_is_flagged_only_for_an_unexplained_red_cell(grade, explained, flagged):
    released = entry("released", providers=[CELL[1], OTHER[1]])
    finding = assess(released, [saved("2", grade, other="PASS")], {}, explained)
    assert (finding is not None) is flagged


@pytest.mark.parametrize(
    ("grades", "expected"),
    [
        (["WRONG", "PASS"], ("2", "1")),
        (["PASS", "WRONG", "PASS", "PASS"], ("3", "2")),
        (["PASS", "PASS"], ("1", None)),
        (["PASS", "WRONG"], None),
    ],
)
def test_passing_since_uses_the_current_streak(grades, expected):
    history = [saved(str(i), grade) for i, grade in enumerate(grades, 1)]
    since = passing_since(entry(), history)
    assert (since and (since[0].version, since[1] and since[1].version)) == expected


def test_passing_since_ignores_results_without_the_cell():
    other = ("finish.text", "gemini")
    assert passing_since(entry(), [saved("1", "PASS", other)]) is None
    first, before = passing_since(entry(), [saved("1", "PASS", other), saved("2", "PASS")])
    assert (first.version, before.version) == ("2", "1")


@pytest.fixture
def repo(tmp_path, monkeypatch):
    (tmp_path / "results/sample").mkdir(parents=True)
    for version in ("1.9.0", "1.10.0"):
        (tmp_path / f"results/sample/{version}.json").write_text("{}")
    grades = {"1.9.0": "PASS", "1.10.0": "WRONG"}
    monkeypatch.setattr(
        upstream, "load_results_grades", lambda path: saved(path.stem, grades[path.stem])
    )

    def write(*entries):
        (tmp_path / "results/upstream.json").write_text(json.dumps(entries))
        return tmp_path

    return write


def test_report_orders_versions_and_reads_each_item_once(repo):
    requested = []

    def get(url):
        requested.append(url)
        return {"state": "closed", "state_reason": "not_planned"}

    text, complete = report(repo(entry(), entry("confirmed")), get)
    assert complete and len(requested) == 1
    assert (
        text.count("- sample, o/r#1: o/r#1 is closed as not planned, but not every cell passes")
        == 2
    )
    assert "## Unresolved, nothing new\n\nnone" in text and "Not read" not in text


@pytest.mark.parametrize(
    "error",
    [
        HTTPError(ISSUE, 403, "rate limit exceeded", {}, None),
        HTTPError(ISSUE, 429, "Too Many Requests", {}, None),
        TimeoutError("timed out"),
    ],
    ids=["forbidden", "rate-limit", "timeout"],
)
def test_report_says_what_it_could_not_read(repo, error):
    def get(url):
        raise error

    text, complete = report(repo(entry()), get)
    assert not complete
    assert f"## Not read\n\n- o/r#1: {error}" in text


def test_report_lists_a_link_it_does_not_know(repo):
    link = "https://example.com/bugs/1"
    text, complete = report(repo(entry(issue=link)), lambda url: pytest.fail("unexpected request"))
    assert not complete
    assert f"- sample, {link}: `reported`" in text
    assert f"## Not read\n\n- {link}: not a GitHub issue or pull request" in text


def test_report_checks_a_disputed_entry(repo):
    text, _ = report(repo(entry("disputed")), lambda url: {"state": "closed"})
    assert "- sample, o/r#1: o/r#1 is closed as completed, but not every cell passes" in text


@pytest.mark.parametrize("issue", [ISSUE, None])
def test_report_flags_a_released_fix_that_fails_again(repo, issue):
    other = repo() / "results/other"
    other.mkdir()
    (other / "1.10.0.json").write_text("{}")
    # The open report belongs to another library, so it doesn't explain the cell.
    root = repo(entry("released", issue=issue), entry(library="other"))
    text, _ = report(root, lambda url: {"state": "open"})
    name = "o/r#1" if issue else "no link"
    assert f"- sample, {name}: `released`, but still failing in 1.10.0: {RED}." in text


def test_report_skips_settled_entries_and_their_requests(repo):
    root = repo(entry("documented-behavior", issue=None), entry("wontfix"), entry("released"))
    text, complete = report(root, lambda url: pytest.fail("unexpected request"))
    assert complete
    # The other two entries explain the cell, so the released one isn't flagged.
    assert "## To check\n\nnone" in text


def test_main_writes_the_summary_and_fails_when_incomplete(tmp_path, monkeypatch, capsys):
    summary = tmp_path / "summary"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    for complete in (True, False):
        monkeypatch.setattr(upstream, "report", lambda *args, ok=complete: ("text\n", ok))
        assert upstream.main() == (0 if complete else 1)
    assert summary.read_text() == capsys.readouterr().out == "text\ntext\n"
