import json
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import get_args

import pytest

from wiretruth.checks import CHECKS, Status
from wiretruth.formats import (
    ErrorCategory,
    JsonObject,
    JsonValue,
    LibraryInfo,
    Observation,
    ObservedError,
    ObservedFinish,
    ObservedText,
    ObservedUsage,
    StreamInfo,
    StructuredResult,
    Surface,
    ToolCall,
    Truth,
    TruthError,
    Usage,
    build_exchange,
    load_fixture,
    load_scenario,
)
from wiretruth.providers import openai_chat, openai_responses
from wiretruth.replay import LoggedRequest

REPO = Path(__file__).resolve().parents[2]
FIELDS = ("input", "cached_input", "output", "reasoning", "total")
TEXT = "Soupe au café · σούπα · 味噌汁 🍲"
CALL = ToolCall("tide-1", "tide_times", '{"port":"Brest"}', True, {"port": "Brest"})
PARTIAL = replace(CALL, arguments_raw='{"port":"Bre', arguments_parsed_ok=False, arguments=None)
TRUTH = Truth(
    "length", "length", TEXT, (CALL,), None, None, False, Usage(10, 2, 5, 1, 15, {}, None)
)
OBS = Observation(
    LibraryInfo("sample", "1.0", "python", "sample.call"),
    "returned",
    None,
    None,
    ObservedFinish("length", "length", "primary", "choices[0].finish_reason"),
    ObservedText(TEXT, "primary"),
    StructuredResult(True, False, None),
    (CALL,),
    ObservedUsage(10, 2, 5, 1, 15, dict.fromkeys(FIELDS, "primary")),
    StreamInfo(True, False, 3),
    (),
    1,
)


def raised(category: ErrorCategory = "parse", **changes: object) -> Observation:
    return replace(
        OBS,
        outcome="raised",
        error=ObservedError("sample.ReadError", "Incomplete tide times", category, None, None),
        **changes,
    )


def usage(**changes: object) -> Observation:
    assert OBS.usage is not None
    return replace(OBS, usage=replace(OBS.usage, **changes))


@pytest.mark.parametrize("provider", [openai_chat, openai_responses])
def test_openai_inclusive_usage_truth_and_checks(provider):
    input_field, output_field = (
        ("prompt_tokens", "completion_tokens")
        if provider is openai_chat
        else ("input_tokens", "output_tokens")
    )
    exchange = build_exchange(
        {
            "match": {
                "method": "POST",
                "path": provider.build_request(
                    load_scenario(REPO / "suite/scenarios/usage/reasoning-tokens.json").call,
                    provider.DEFAULT_MODEL,
                ).path,
            },
            "response": {
                "status": 200,
                "headers": {"content-type": "application/json"},
                "end": "clean",
                "body": {
                    "json": {
                        "usage": {
                            input_field: 1500,
                            f"{input_field}_details": {"cached_tokens": 1024},
                            output_field: 100,
                            f"{output_field}_details": {"reasoning_tokens": 80},
                            "total_tokens": 1600,
                        }
                    }
                },
            },
        }
    )
    truth = replace(TRUTH, usage=Usage(**provider.extract_truth([exchange], None)["usage"]))
    assert (truth.usage.input, truth.usage.cached_input) == (1500, 1024)
    assert (truth.usage.output, truth.usage.reasoning, truth.usage.total) == (100, 80, 1600)
    obs = usage(input=1500, cached_input=1024, output=100, reasoning=80, total=1600)
    for total in (1600, None):
        assert (
            CHECKS["usage_total_reconciles"](
                replace(obs, usage=replace(obs.usage, total=total)), truth, (), {}
            ).status
            == "SATISFIED"
        )
    args = {"fields": ["cached_input", "reasoning"]}
    assert CHECKS["usage_matches_truth"](obs, truth, (), args).status == "SATISFIED"
    assert (
        CHECKS["usage_total_reconciles"](usage(total=2704), truth, (), {}).status == "CONTRADICTED"
    )
    assert (
        CHECKS["usage_matches_truth"](usage(cached_input=0), truth, (), args).status
        == "CONTRADICTED"
    )


def request(body: JsonValue = None) -> LoggedRequest:
    return LoggedRequest("POST", "/v1/chat/completions", {}, {}, body, None, "", 0, True)


# Each check and every status it can return.
CASES = [
    ("finish_is", OBS, TRUTH, (), {"value": "length"}, "SATISFIED"),
    ("finish_is", OBS, TRUTH, (), {"value": "stop"}, "CONTRADICTED"),
    ("finish_is", replace(OBS, finish=None), TRUTH, (), {"value": "length"}, "NOT_OBSERVABLE"),
    ("finish_is_not", OBS, TRUTH, (), {"value": "stop"}, "SATISFIED"),
    ("finish_is_not", OBS, TRUTH, (), {"value": "length"}, "CONTRADICTED"),
    ("raw_finish_matches_truth", OBS, TRUTH, (), {}, "SATISFIED"),
    (
        "raw_finish_matches_truth",
        OBS,
        replace(TRUTH, raw_finish="wiretruth_unknown_reason"),
        (),
        {},
        "CONTRADICTED",
    ),
    ("raw_finish_matches_truth", replace(OBS, finish=None), TRUTH, (), {}, "NOT_OBSERVABLE"),
    ("truncation_is_signalled", OBS, TRUTH, (), {}, "SATISFIED"),
    (
        "truncation_is_signalled",
        replace(OBS, finish=ObservedFinish("stop", "stop", "primary", "finish_reason")),
        TRUTH,
        (),
        {},
        "CONTRADICTED",
    ),
    ("truncation_is_signalled", raised(finish=None), TRUTH, (), {}, "NOT_OBSERVABLE"),
    ("text_matches_truth", OBS, TRUTH, (), {}, "SATISFIED"),
    (
        "text_matches_truth",
        replace(OBS, text=ObservedText("Chess: 1. e4", "primary")),
        TRUTH,
        (),
        {},
        "CONTRADICTED",
    ),
    ("text_matches_truth", replace(OBS, text=None), TRUTH, (), {}, "NOT_OBSERVABLE"),
    ("no_replacement_chars", OBS, TRUTH, (), {}, "SATISFIED"),
    (
        "no_replacement_chars",
        replace(OBS, text=ObservedText("Caf\ufffd", "primary")),
        TRUTH,
        (),
        {},
        "CONTRADICTED",
    ),
    ("no_replacement_chars", replace(OBS, text=None), TRUTH, (), {}, "NOT_OBSERVABLE"),
    ("no_success_structured_value", OBS, TRUTH, (), {}, "SATISFIED"),
    (
        "no_success_structured_value",
        replace(OBS, structured=StructuredResult(True, True, {"soup": "miso"})),
        TRUTH,
        (),
        {},
        "CONTRADICTED",
    ),
    (
        "no_success_structured_value",
        replace(OBS, structured=StructuredResult(False, False, None)),
        TRUTH,
        (),
        {},
        "NOT_OBSERVABLE",
    ),
    ("tool_calls_match_truth", OBS, TRUTH, (), {}, "SATISFIED"),
    (
        "tool_calls_match_truth",
        replace(OBS, tool_calls=(replace(CALL, name="chess_opening"),)),
        TRUTH,
        (),
        {},
        "CONTRADICTED",
    ),
    ("tool_calls_match_truth", raised(tool_calls=()), TRUTH, (), {}, "NOT_OBSERVABLE"),
    ("no_complete_tool_call_from_partial_args", OBS, TRUTH, (), {}, "SATISFIED"),
    (
        "no_complete_tool_call_from_partial_args",
        OBS,
        replace(TRUTH, tool_calls=(PARTIAL,)),
        (),
        {},
        "CONTRADICTED",
    ),
    ("usage_matches_truth", OBS, TRUTH, (), {"fields": ["input", "output"]}, "SATISFIED"),
    ("usage_matches_truth", usage(output=7), TRUTH, (), {"fields": ["output"]}, "CONTRADICTED"),
    (
        "usage_matches_truth",
        replace(OBS, usage=None),
        TRUTH,
        (),
        {"fields": ["output"]},
        "NOT_OBSERVABLE",
    ),
    ("usage_total_reconciles", OBS, TRUTH, (), {}, "SATISFIED"),
    ("usage_total_reconciles", usage(total=99), TRUTH, (), {}, "CONTRADICTED"),
    ("usage_total_reconciles", replace(OBS, usage=None), TRUTH, (), {}, "NOT_OBSERVABLE"),
    ("outcome_is_error", raised(), TRUTH, (), {}, "SATISFIED"),
    ("outcome_is_error", OBS, TRUTH, (), {}, "CONTRADICTED"),
    ("outcome_is_error", raised(), TRUTH, (), {"categories": ["truncation"]}, "NOT_OBSERVABLE"),
    ("outcome_is_returned", OBS, TRUTH, (), {}, "SATISFIED"),
    ("outcome_is_returned", raised(), TRUTH, (), {}, "CONTRADICTED"),
    ("outcome_is_returned", replace(OBS, outcome="unsupported"), TRUTH, (), {}, "NOT_OBSERVABLE"),
    ("stream_not_reported_complete", OBS, TRUTH, (), {}, "SATISFIED"),
    (
        "stream_not_reported_complete",
        replace(OBS, stream=StreamInfo(True, True, 3)),
        TRUTH,
        (),
        {},
        "CONTRADICTED",
    ),
    (
        "stream_not_reported_complete",
        replace(OBS, stream=StreamInfo(True, None, 3)),
        TRUTH,
        (),
        {},
        "NOT_OBSERVABLE",
    ),
    (
        "request_field_equals",
        OBS,
        TRUTH,
        (request({"stream": True}),),
        {"path": "stream", "value": True},
        "SATISFIED",
    ),
    (
        "request_field_equals",
        OBS,
        TRUTH,
        (request({"stream": False}),),
        {"path": "stream", "value": True},
        "CONTRADICTED",
    ),
    (
        "request_field_equals",
        OBS,
        TRUTH,
        (request({}),),
        {"path": "stream", "value": True},
        "CONTRADICTED",
    ),
    (
        "request_field_equals",
        OBS,
        TRUTH,
        (request(),),
        {"path": "stream", "value": True},
        "NOT_OBSERVABLE",
    ),
    (
        "request_field_any_equals",
        OBS,
        TRUTH,
        (request({"max_tokens": 16}),),
        {"paths": ["max_tokens", "max_completion_tokens"], "value": 16},
        "SATISFIED",
    ),
    (
        "request_field_any_equals",
        OBS,
        TRUTH,
        (request({"max_completion_tokens": 16}),),
        {"paths": ["max_tokens", "max_completion_tokens"], "value": 16},
        "SATISFIED",
    ),
    (
        "request_field_any_equals",
        OBS,
        TRUTH,
        (request({"max_tokens": 16, "max_completion_tokens": 16}),),
        {"paths": ["max_tokens", "max_completion_tokens"], "value": 16},
        "SATISFIED",
    ),
    (
        "request_field_any_equals",
        OBS,
        TRUTH,
        (request({}),),
        {"paths": ["max_tokens", "max_completion_tokens"], "value": 16},
        "CONTRADICTED",
    ),
    (
        "request_field_any_equals",
        OBS,
        TRUTH,
        (request({"max_completion_tokens": 32}),),
        {"paths": ["max_tokens", "max_completion_tokens"], "value": 16},
        "CONTRADICTED",
    ),
    (
        "request_field_any_equals",
        OBS,
        TRUTH,
        (request({"max_tokens": 16, "max_completion_tokens": 32}),),
        {"paths": ["max_tokens", "max_completion_tokens"], "value": 16},
        "CONTRADICTED",
    ),
    (
        "request_field_any_equals",
        OBS,
        TRUTH,
        (request(),),
        {"paths": ["max_tokens", "max_completion_tokens"], "value": 16},
        "NOT_OBSERVABLE",
    ),
    ("request_field_absent", OBS, TRUTH, (request({}),), {"path": "stream"}, "SATISFIED"),
    (
        "request_field_absent",
        OBS,
        TRUTH,
        (request({"stream": None}),),
        {"path": "stream"},
        "CONTRADICTED",
    ),
    ("request_count_at_most", OBS, TRUTH, (request(),), {"n": 1}, "SATISFIED"),
    ("request_count_at_most", OBS, TRUTH, (request(),), {"n": 0}, "CONTRADICTED"),
]


@pytest.mark.parametrize(
    ("name", "obs", "truth", "log", "args", "status"),
    CASES,
    ids=[f"{row[0]}-{row[-1]}" for row in CASES],
)
def test_check_statuses(
    name: str,
    obs: Observation,
    truth: Truth,
    log: Sequence[LoggedRequest],
    args: JsonObject,
    status: Status,
) -> None:
    result = CHECKS[name](obs, truth, log, args)
    assert result.status == status
    assert result.evidence


def test_registry_and_status_table_are_complete() -> None:
    expected = {
        "finish_is",
        "finish_is_not",
        "raw_finish_matches_truth",
        "truncation_is_signalled",
        "text_matches_truth",
        "no_replacement_chars",
        "no_success_structured_value",
        "tool_calls_match_truth",
        "no_complete_tool_call_from_partial_args",
        "usage_matches_truth",
        "usage_total_reconciles",
        "outcome_is_error",
        "outcome_is_returned",
        "stream_not_reported_complete",
        "request_field_equals",
        "request_field_any_equals",
        "request_field_absent",
        "request_count_at_most",
    }
    assert set(CHECKS) == expected
    two_statuses = {
        "finish_is_not",
        "no_complete_tool_call_from_partial_args",
        "request_field_absent",
        "request_count_at_most",
    }
    for name in CHECKS:
        assert {row[-1] for row in CASES if row[0] == name} == set(get_args(Status)) - (
            {"NOT_OBSERVABLE"} if name in two_statuses else set()
        )


@pytest.mark.parametrize("name", CHECKS)
def test_unknown_args_are_rejected_before_checking_observation(name: str) -> None:
    args = next(row[4] for row in CASES if row[0] == name)
    with pytest.raises(ValueError, match="invalid check args"):
        CHECKS[name](OBS, TRUTH, (), {**args, "typo": True})


@pytest.mark.parametrize(
    ("name", "args"),
    [
        *[
            (name, args)
            for name in ("finish_is", "finish_is_not")
            for args in ({}, {"value": None}, {"value": []}, {"value": 1}, {"value": "MAX_TOKENS"})
        ],
        *[
            ("usage_matches_truth", args)
            for args in (
                {},
                {"fields": []},
                {"fields": "input"},
                {"fields": [1]},
                {"fields": ["tokens"]},
                {"fields": None},
            )
        ],
        *[
            ("outcome_is_error", {"categories": value})
            for value in (None, [], "parse", [True], ["timeout"])
        ],
        *[
            (name, {"path": path, **({"value": True} if name == "request_field_equals" else {})})
            for name in ("request_field_equals", "request_field_absent")
            for path in (None, 1, [], "", ".stream", "stream.", "stream..used")
        ],
        ("request_field_equals", {"path": "stream"}),
        ("request_field_equals", {"value": True}),
        ("request_field_absent", {}),
        *[
            ("request_field_any_equals", {"paths": value, "value": 16})
            for value in (None, "a", [], ["a"], ["a", "a"], ["a", 1], ["a", "b."])
        ],
        ("request_field_any_equals", {"paths": ["a", "b"]}),
        ("request_field_any_equals", {"value": 16}),
        *[("request_count_at_most", {"n": value}) for value in (-1, True, 1.0, "1", None)],
        ("request_count_at_most", {}),
    ],
)
def test_bad_args_raise_value_error(name: str, args: JsonObject) -> None:
    with pytest.raises(ValueError):
        CHECKS[name](OBS, TRUTH, (), args)


@pytest.mark.parametrize("surface", ["raw", "absent"])
@pytest.mark.parametrize("value", ["length", "stop", None])
@pytest.mark.parametrize("name", ["finish_is", "truncation_is_signalled"])
def test_nonprimary_finish_neither_satisfies_nor_contradicts(
    name: str, surface: Surface, value: str | None
) -> None:
    obs = replace(OBS, finish=ObservedFinish(value, value, surface, "provider_details.finish"))
    args = {} if name == "truncation_is_signalled" else {"value": "length"}
    assert CHECKS[name](obs, TRUTH, (), args).status == "NOT_OBSERVABLE"


@pytest.mark.parametrize("surface", ["raw", "absent"])
def test_finish_is_not_counts_a_nonprimary_finish_as_satisfied(surface: Surface) -> None:
    obs = replace(
        OBS, finish=ObservedFinish("length", "length", surface, "provider_details.finish")
    )
    assert CHECKS["finish_is_not"](obs, TRUTH, (), {"value": "length"}).status == "SATISFIED"
    assert (
        CHECKS["finish_is_not"](replace(OBS, finish=None), TRUTH, (), {"value": "length"}).status
        == "SATISFIED"
    )


@pytest.mark.parametrize("name", ["finish_is", "truncation_is_signalled"])
def test_documented_error_side_finish(name: str) -> None:
    obs = raised(finish=ObservedFinish("length", "length", "primary", "error.finishReason"))
    args = {"value": "length"} if name == "finish_is" else {}
    result = CHECKS[name](obs, TRUTH, (), args)
    assert result.status == "SATISFIED"
    assert "primary: error.finishReason" in result.evidence


@pytest.mark.parametrize("category", ["parse", "validation"])
def test_generic_error_without_finish_does_not_signal_truncation(category: ErrorCategory) -> None:
    assert (
        CHECKS["truncation_is_signalled"](raised(category, finish=None), TRUTH, (), {}).status
        == "NOT_OBSERVABLE"
    )


@pytest.mark.parametrize("error_signal", [False, True])
def test_truncation_satisfaction_precedes_structured_success(error_signal: bool) -> None:
    obs = raised("truncation", finish=None) if error_signal else OBS
    obs = replace(obs, structured=StructuredResult(True, True, {"recipe": "soup"}))
    assert CHECKS["truncation_is_signalled"](obs, TRUTH, (), {}).status == "SATISFIED"
    assert CHECKS["no_success_structured_value"](obs, TRUTH, (), {}).status == "CONTRADICTED"


def test_truncation_error_precedes_primary_stop() -> None:
    obs = raised("truncation", finish=ObservedFinish("stop", "stop", "primary", "finish"))
    assert CHECKS["truncation_is_signalled"](obs, TRUTH, (), {}).status == "SATISFIED"


@pytest.mark.parametrize("value", ["stop", "tool_calls"])
def test_primary_success_finish_contradicts_truncation(value: str) -> None:
    obs = replace(OBS, finish=ObservedFinish(value, value, "primary", "finish"))
    assert CHECKS["truncation_is_signalled"](obs, TRUTH, (), {}).status == "CONTRADICTED"


def test_raised_precedes_finish_and_stream_contradictions() -> None:
    obs = raised(stream=StreamInfo(True, True, 3))
    assert CHECKS["finish_is_not"](obs, TRUTH, (), {"value": "length"}).status == "SATISFIED"
    assert CHECKS["stream_not_reported_complete"](obs, TRUTH, (), {}).status == "SATISFIED"


@pytest.mark.parametrize("name", ["text_matches_truth", "no_replacement_chars"])
@pytest.mark.parametrize(
    "text",
    [
        ObservedText(TEXT, "raw"),
        ObservedText("\ufffd", "raw"),
        ObservedText(TEXT, "absent"),
        ObservedText(None, "primary"),
    ],
)
def test_text_requires_primary_nonnull_value(name: str, text: ObservedText) -> None:
    assert CHECKS[name](replace(OBS, text=text), TRUTH, (), {}).status == "NOT_OBSERVABLE"


@pytest.mark.parametrize("text", ["", "Café", "σούπα", "将棋", "🌊"])
def test_text_compares_exact_unicode(text: str) -> None:
    obs = replace(OBS, text=ObservedText(text, "primary"))
    truth = replace(TRUTH, text=text)
    assert CHECKS["text_matches_truth"](obs, truth, (), {}).status == "SATISFIED"
    assert CHECKS["no_replacement_chars"](obs, truth, (), {}).status == "SATISFIED"


def test_text_does_not_normalize_unicode_or_accept_empty_for_nonempty_truth() -> None:
    obs = replace(OBS, text=ObservedText("café", "primary"))
    assert (
        CHECKS["text_matches_truth"](obs, replace(TRUTH, text="cafe\u0301"), (), {}).status
        == "CONTRADICTED"
    )
    obs = replace(OBS, text=ObservedText("", "primary"))
    assert CHECKS["text_matches_truth"](obs, TRUTH, (), {}).status == "CONTRADICTED"


@pytest.mark.parametrize("truth_text", [None, ""])
@pytest.mark.parametrize(
    "text,status",
    [
        (None, "SATISFIED"),
        (ObservedText(None, "absent"), "SATISFIED"),
        (ObservedText(None, "primary"), "SATISFIED"),
        (ObservedText("", "primary"), "SATISFIED"),
        (ObservedText("Invented answer", "primary"), "CONTRADICTED"),
        (ObservedText(None, "raw"), "NOT_OBSERVABLE"),
        (ObservedText("", "raw"), "NOT_OBSERVABLE"),
        (ObservedText("Invented answer", "raw"), "NOT_OBSERVABLE"),
    ],
)
def test_text_reports_none_for_null_or_empty_truth(truth_text, text, status) -> None:
    result = CHECKS["text_matches_truth"](
        replace(OBS, text=text), replace(TRUTH, text=truth_text), (), {}
    )
    assert result.status == status


@pytest.mark.parametrize("field", FIELDS)
def test_each_usage_field_accepts_all_alternatives(field: str) -> None:
    truth = replace(
        TRUTH, usage=replace(TRUTH.usage, alternatives={field: {"reading_a": 7, "reading_b": 9}})
    )
    for value in (7, 9):
        assert (
            CHECKS["usage_matches_truth"](
                usage(**{field: value}), truth, (), {"fields": [field]}
            ).status
            == "SATISFIED"
        )


@pytest.mark.parametrize("surface", ["raw", "absent"])
@pytest.mark.parametrize("value", [5, 99])
def test_usage_comparisons_require_primary(surface: Surface, value: int) -> None:
    obs = usage(output=value, surface={**dict.fromkeys(FIELDS, "primary"), "output": surface})
    assert (
        CHECKS["usage_matches_truth"](obs, TRUTH, (), {"fields": ["output"]}).status
        == "NOT_OBSERVABLE"
    )


@pytest.mark.parametrize(
    "check,args,field",
    [
        ("usage_matches_truth", {"fields": ["output"]}, "output"),
        ("usage_total_reconciles", {}, "total"),
    ],
)
def test_real_null_truth_distinguishes_none_from_invented_usage(
    check: str, args: JsonObject, field: str
) -> None:
    truth = load_fixture(REPO / "suite/fixtures/openai-chat/truncation.text-stream.json").truth
    assert getattr(truth.usage, field) is None
    for obs in (replace(OBS, usage=None), usage(**{field: None})):
        result = CHECKS[check](obs, truth, (), args)
        assert result.status == "SATISFIED"
        assert "library reported none" in result.evidence
    for value in (0, 15):
        result = CHECKS[check](usage(**{field: value}), truth, (), args)
        assert result.status == "CONTRADICTED"
        assert "wire carried no" in result.evidence


@pytest.mark.parametrize(
    "check,args,field",
    [
        ("usage_matches_truth", {"fields": ["output"]}, "output"),
        ("usage_total_reconciles", {}, "total"),
    ],
)
def test_null_truth_raw_usage_remains_unobservable(
    check: str, args: JsonObject, field: str
) -> None:
    truth = replace(TRUTH, usage=replace(TRUTH.usage, **{field: None}))
    obs = usage(surface={**dict.fromkeys(FIELDS, "primary"), field: "raw"})
    assert CHECKS[check](obs, truth, (), args).status == "NOT_OBSERVABLE"


@pytest.mark.parametrize("output,status", [(5, "NOT_OBSERVABLE"), (9, "CONTRADICTED")])
def test_usage_multifield_fold(output: int, status: Status) -> None:
    obs = usage(input=None, output=output)
    for fields in (["input", "output"], ["output", "input"]):
        result = CHECKS["usage_matches_truth"](obs, TRUTH, (), {"fields": fields})
        assert result.status == status
        assert "usage.input=" in result.evidence and "usage.output=" in result.evidence


@pytest.mark.parametrize(
    "total,status",
    [
        (15, "SATISFIED"),
        (16, "SATISFIED"),
        (17, "SATISFIED"),
        (18, "SATISFIED"),
        (19, "CONTRADICTED"),
    ],
)
def test_total_reconstruction_tries_separate_components(total: int, status: Status) -> None:
    truth = replace(TRUTH, usage=replace(TRUTH.usage, total=total))
    assert CHECKS["usage_total_reconciles"](usage(total=None), truth, (), {}).status == status


def test_total_reconstruction_ignores_raw_components() -> None:
    truth = replace(TRUTH, usage=replace(TRUTH.usage, total=18))
    obs = usage(total=None, surface={**dict.fromkeys(FIELDS, "primary"), "cached_input": "raw"})
    assert CHECKS["usage_total_reconciles"](obs, truth, (), {}).status == "CONTRADICTED"
    obs = usage(total=None, input=None)
    assert CHECKS["usage_total_reconciles"](obs, truth, (), {}).status == "NOT_OBSERVABLE"


def test_total_alternatives_and_primary_components_with_raw_total() -> None:
    truth = replace(TRUTH, usage=replace(TRUTH.usage, alternatives={"total": {"separate": 18}}))
    assert CHECKS["usage_total_reconciles"](usage(total=18), truth, (), {}).status == "SATISFIED"
    obs = usage(total=99, surface={**dict.fromkeys(FIELDS, "primary"), "total": "raw"})
    assert CHECKS["usage_total_reconciles"](obs, TRUTH, (), {}).status == "SATISFIED"
    truth = replace(truth, usage=replace(truth.usage, total=99))
    assert CHECKS["usage_total_reconciles"](usage(total=None), truth, (), {}).status == "SATISFIED"


def test_wrong_primary_total_is_not_rescued_by_components() -> None:
    assert CHECKS["usage_total_reconciles"](usage(total=99), TRUTH, (), {}).status == "CONTRADICTED"


@pytest.mark.parametrize(
    "categories,status",
    [(["parse"], "SATISFIED"), (["truncation"], "NOT_OBSERVABLE")],
)
def test_error_categories(categories: list[str], status: Status) -> None:
    assert (
        CHECKS["outcome_is_error"](raised(), TRUTH, (), {"categories": categories}).status == status
    )


@pytest.mark.parametrize(
    "args,status",
    [
        ({}, "SATISFIED"),
        ({"categories": ["api"]}, "SATISFIED"),
        ({"categories": ["network"]}, "NOT_OBSERVABLE"),
    ],
)
def test_returned_error_object_counts_as_an_error(args: JsonObject, status: Status) -> None:
    obs = replace(raised("api"), outcome="returned")
    assert CHECKS["outcome_is_error"](obs, TRUTH, (), args).status == status


PROVIDER_ERROR = TruthError("Overloaded", None, "overloaded_error", None)


def provider_error(message: str, category: ErrorCategory = "api", **changes: object) -> Observation:
    error = ObservedError("sample.APIError", message, category, None, None)
    return replace(OBS, **{"outcome": "raised", "error": error, **changes})


@pytest.mark.parametrize(
    "obs,truth_error,status",
    [
        (provider_error("Overloaded"), PROVIDER_ERROR, "SATISFIED"),
        (provider_error("upstream said: overloaded (529)"), PROVIDER_ERROR, "SATISFIED"),
        (provider_error("Overloaded", "other"), PROVIDER_ERROR, "SATISFIED"),
        (provider_error("Overloaded", outcome="returned"), PROVIDER_ERROR, "SATISFIED"),
        (
            provider_error("Overloaded"),
            TruthError("  Overloaded\n", None, None, None),
            "SATISFIED",
        ),
        (provider_error("Stream ended without a finish reason"), PROVIDER_ERROR, "NOT_OBSERVABLE"),
        (replace(OBS, outcome="raised"), PROVIDER_ERROR, "NOT_OBSERVABLE"),
        (provider_error("Overloaded"), None, "NOT_OBSERVABLE"),
        (provider_error("Overloaded"), TruthError(" ", None, None, None), "NOT_OBSERVABLE"),
        (OBS, PROVIDER_ERROR, "CONTRADICTED"),
    ],
)
def test_error_check_can_require_the_provider_message(
    obs: Observation, truth_error: TruthError | None, status: Status
) -> None:
    truth = replace(TRUTH, error=truth_error)
    result = CHECKS["outcome_is_error"](obs, truth, (), {"match_truth_message": True})
    assert result.status == status
    assert "truth.error.message=" in result.evidence


def test_error_check_message_matching_also_needs_a_listed_category() -> None:
    truth = replace(TRUTH, error=PROVIDER_ERROR)
    args: JsonObject = {"match_truth_message": True, "categories": ["rate_limit"]}
    result = CHECKS["outcome_is_error"](provider_error("Overloaded"), truth, (), args)
    assert result.status == "NOT_OBSERVABLE"


def test_error_check_without_message_matching_accepts_any_error() -> None:
    truth = replace(TRUTH, error=PROVIDER_ERROR)
    obs = provider_error("Stream ended without a finish reason")
    for args in ({}, {"match_truth_message": False}):
        assert CHECKS["outcome_is_error"](obs, truth, (), args).status == "SATISFIED"


@pytest.mark.parametrize("value", [1, "true", None])
def test_error_check_rejects_a_non_boolean_match_argument(value: JsonValue) -> None:
    with pytest.raises(ValueError, match="match_truth_message must be true or false"):
        CHECKS["outcome_is_error"](OBS, TRUTH, (), {"match_truth_message": value})


@pytest.mark.parametrize("error", [None, raised("api").error])
def test_unsupported_outcome_does_not_satisfy_error_check(error) -> None:
    obs = replace(OBS, outcome="unsupported", error=error)
    assert CHECKS["outcome_is_error"](obs, TRUTH, (), {}).status == "NOT_OBSERVABLE"


@pytest.mark.parametrize(
    "obs,truth,status",
    [
        (replace(raised("api"), outcome="returned"), TRUTH, "CONTRADICTED"),
        (raised("validation"), TRUTH, "CONTRADICTED"),
        (raised("api"), replace(TRUTH, error={"message": "Server busy"}), "NOT_OBSERVABLE"),
        (OBS, replace(TRUTH, error={"message": "Server busy"}), "NOT_OBSERVABLE"),
    ],
)
def test_outcome_is_returned_only_judges_an_error_free_wire(obs, truth, status) -> None:
    assert CHECKS["outcome_is_returned"](obs, truth, (), {}).status == status


def test_tool_calls_ignore_raw_json_formatting() -> None:
    obs = replace(OBS, tool_calls=(replace(CALL, arguments_raw='{ "port": "Brest" }'),))
    assert CHECKS["tool_calls_match_truth"](obs, TRUTH, (), {}).status == "SATISFIED"


@pytest.mark.parametrize(
    "calls",
    [(replace(CALL, id="other"),), (replace(CALL, arguments={"port": "Osaka"}),), (CALL, CALL)],
)
def test_tool_call_mismatches(calls: tuple[ToolCall, ...]) -> None:
    assert (
        CHECKS["tool_calls_match_truth"](replace(OBS, tool_calls=calls), TRUTH, (), {}).status
        == "CONTRADICTED"
    )


@pytest.mark.parametrize("observed_id", ["call_0", None])
def test_tool_calls_accept_any_id_when_the_wire_has_none(observed_id: str | None) -> None:
    truth = replace(TRUTH, tool_calls=(replace(CALL, id=None),))
    obs = replace(OBS, tool_calls=(replace(CALL, id=observed_id),))
    assert CHECKS["tool_calls_match_truth"](obs, truth, (), {}).status == "SATISFIED"
    obs = replace(OBS, tool_calls=(replace(CALL, id=observed_id, name="ferry_times"),))
    assert CHECKS["tool_calls_match_truth"](obs, truth, (), {}).status == "CONTRADICTED"


def test_no_calls_returned_against_expected_ones_contradicts() -> None:
    obs = replace(OBS, tool_calls=())
    assert CHECKS["tool_calls_match_truth"](obs, TRUTH, (), {}).status == "CONTRADICTED"
    obs = replace(raised(), outcome="returned", tool_calls=())
    assert CHECKS["tool_calls_match_truth"](obs, TRUTH, (), {}).status == "NOT_OBSERVABLE"


def test_tool_calls_empty_truth_and_unavailable_arguments() -> None:
    empty = replace(TRUTH, tool_calls=())
    assert (
        CHECKS["tool_calls_match_truth"](replace(OBS, tool_calls=()), empty, (), {}).status
        == "SATISFIED"
    )
    assert CHECKS["tool_calls_match_truth"](OBS, empty, (), {}).status == "CONTRADICTED"
    assert (
        CHECKS["tool_calls_match_truth"](replace(OBS, tool_calls=(PARTIAL,)), TRUTH, (), {}).status
        == "NOT_OBSERVABLE"
    )


def test_tool_calls_compare_in_order_and_json_types() -> None:
    other = replace(CALL, id="tide-2")
    truth = replace(TRUTH, tool_calls=(CALL, other))
    obs = replace(OBS, tool_calls=(other, CALL))
    assert CHECKS["tool_calls_match_truth"](obs, truth, (), {}).status == "CONTRADICTED"
    truth = replace(TRUTH, tool_calls=(replace(CALL, arguments={"count": 1}),))
    obs = replace(OBS, tool_calls=(replace(CALL, arguments={"count": True}),))
    assert CHECKS["tool_calls_match_truth"](obs, truth, (), {}).status == "CONTRADICTED"


@pytest.mark.parametrize("call", [CALL, replace(CALL, id=None)])
def test_repaired_tool_args_are_rejected_against_partial_truth(call: ToolCall) -> None:
    truth = replace(TRUTH, tool_calls=(PARTIAL,))
    obs = replace(OBS, tool_calls=(call,))
    result = CHECKS["no_complete_tool_call_from_partial_args"](obs, truth, (), {})
    assert result.status == "CONTRADICTED"
    assert "tool_calls[0]" in result.evidence
    assert f"id={json.dumps(call.id)}" in result.evidence
    assert "arguments_parsed_ok=true" in result.evidence
    assert "truth.arguments_parsed_ok=false" in result.evidence


@pytest.mark.parametrize("finish", ["length", "stop"])
@pytest.mark.parametrize("truth_calls", [(PARTIAL,), (CALL,), ()])
def test_unparsed_tool_args_are_visibly_partial(finish, truth_calls) -> None:
    obs = replace(
        OBS, tool_calls=(PARTIAL,), finish=ObservedFinish(finish, finish, "primary", "finish")
    )
    truth = replace(TRUTH, tool_calls=truth_calls)
    assert (
        CHECKS["no_complete_tool_call_from_partial_args"](obs, truth, (), {}).status == "SATISFIED"
    )
    expected = "SATISFIED" if finish == "length" else "CONTRADICTED"
    assert CHECKS["truncation_is_signalled"](obs, truth, (), {}).status == expected


def test_unmatched_parsed_tool_call_against_partial_truth_is_contradicted() -> None:
    invented = replace(CALL, id="tide-9")
    obs = replace(OBS, tool_calls=(PARTIAL, invented))
    result = CHECKS["no_complete_tool_call_from_partial_args"](
        obs, replace(TRUTH, tool_calls=(PARTIAL,)), (), {}
    )
    assert result.status == "CONTRADICTED"
    assert result.evidence == (
        'tool_calls[1] id="tide-9" returned without error; '
        "arguments_parsed_ok=true, truth.arguments_parsed_ok=null"
    )


def test_repaired_tool_args_match_truth_by_id_before_position() -> None:
    other = replace(CALL, id="tide-2")
    truth = replace(TRUTH, tool_calls=(other, PARTIAL))
    obs = replace(OBS, tool_calls=(CALL, other))
    assert (
        CHECKS["no_complete_tool_call_from_partial_args"](obs, truth, (), {}).status
        == "CONTRADICTED"
    )


@pytest.mark.parametrize("surface,status", [("primary", "SATISFIED"), ("raw", "CONTRADICTED")])
def test_primary_error_finish_signals_an_error_for_partial_calls(
    surface: Surface, status: Status
) -> None:
    obs = replace(
        OBS,
        finish=ObservedFinish("error", "error", surface, "finish_reason"),
        tool_calls=(CALL,),
    )
    truth = replace(TRUTH, tool_calls=(PARTIAL,))
    assert CHECKS["no_complete_tool_call_from_partial_args"](obs, truth, (), {}).status == status


@pytest.mark.parametrize("outcome", ["raised", "returned"])
def test_tool_args_error_object_satisfies_before_repaired_args(outcome) -> None:
    obs = replace(raised(), outcome=outcome)
    truth = replace(TRUTH, tool_calls=(PARTIAL,))
    assert (
        CHECKS["no_complete_tool_call_from_partial_args"](obs, truth, (), {}).status == "SATISFIED"
    )


@pytest.mark.parametrize("raw", ['{"port":"Brest","port":"Brest"}', '{"tide": 1e400}'])
def test_partial_args_trust_the_parsed_flag_and_errors_satisfy(raw: str) -> None:
    obs = replace(OBS, tool_calls=(replace(CALL, arguments_raw=raw),))
    assert (
        CHECKS["no_complete_tool_call_from_partial_args"](obs, TRUTH, (), {}).status == "SATISFIED"
    )
    obs = raised(tool_calls=(PARTIAL,))
    assert (
        CHECKS["no_complete_tool_call_from_partial_args"](obs, TRUTH, (), {}).status == "SATISFIED"
    )
    obs = replace(OBS, tool_calls=())
    assert (
        CHECKS["no_complete_tool_call_from_partial_args"](obs, TRUTH, (), {}).status == "SATISFIED"
    )


@pytest.mark.parametrize(
    "body,path,value",
    [
        ({"stream_options": {"include_usage": True}}, "stream_options.include_usage", True),
        ({"messages": [{"content": "潮汐 🌊"}]}, "messages.0.content", "潮汐 🌊"),
        ([{"x": None}], "0.x", None),
    ],
)
def test_request_paths(body: JsonValue, path: str, value: JsonValue) -> None:
    result = CHECKS["request_field_equals"](
        OBS, TRUTH, (request(body),), {"path": path, "value": value}
    )
    assert result.status == "SATISFIED"


@pytest.mark.parametrize(
    "body,path",
    [
        (None, "stream"),
        ({"messages": []}, "messages.0"),
        ({"stream": True}, "stream.used"),
        ({"messages": []}, "messages.word"),
        ({"0": True}, "0"),
    ],
)
def test_missing_request_paths(body: JsonValue, path: str) -> None:
    log = (request(body),)
    result = CHECKS["request_field_equals"](OBS, TRUTH, log, {"path": path, "value": None})
    assert result.status == ("NOT_OBSERVABLE" if body is None else "CONTRADICTED")
    assert f"request[0].json_body.{path}=absent" in result.evidence
    assert CHECKS["request_field_absent"](OBS, TRUTH, log, {"path": path}).status == "SATISFIED"


@pytest.mark.parametrize(
    "bodies,status",
    [
        ([{"stream": True}, {"stream": True}], "SATISFIED"),
        ([{}, {"stream": True}], "CONTRADICTED"),
        ([{"stream": True}, {}], "CONTRADICTED"),
        ([None, {"stream": True}], "NOT_OBSERVABLE"),
        ([{"stream": True}, None], "NOT_OBSERVABLE"),
        ([None, {}], "CONTRADICTED"),
        ([None, {"stream": False}], "CONTRADICTED"),
        ([{}, {"stream": False}], "CONTRADICTED"),
        ([{"stream": False}, {}], "CONTRADICTED"),
    ],
)
def test_request_equals_checks_every_request(bodies: list[JsonValue], status: Status) -> None:
    result = CHECKS["request_field_equals"](
        OBS, TRUTH, tuple(map(request, bodies)), {"path": "stream", "value": True}
    )
    assert result.status == status
    assert "request[0]" in result.evidence and "request[1]" in result.evidence


@pytest.mark.parametrize(
    "bodies,status",
    [
        ([{"a": 1}, {"b": 1}], "SATISFIED"),
        ([{"a": 1}, {}], "CONTRADICTED"),
        ([None, {"b": 1}], "NOT_OBSERVABLE"),
        ([None, {"b": 2}], "CONTRADICTED"),
        ([{"a": 1, "b": None}], "CONTRADICTED"),
        ([{"a": True}], "CONTRADICTED"),
        ([], "NOT_OBSERVABLE"),
    ],
)
def test_any_equals_checks_every_request(bodies: list[JsonValue], status: Status) -> None:
    result = CHECKS["request_field_any_equals"](
        OBS, TRUTH, tuple(map(request, bodies)), {"paths": ["a", "b"], "value": 1}
    )
    assert result.status == status


def test_absent_checks_later_requests_and_zero_requests() -> None:
    assert (
        CHECKS["request_field_absent"](
            OBS, TRUTH, (request(), request({"x": None})), {"path": "x"}
        ).status
        == "CONTRADICTED"
    )
    assert CHECKS["request_field_absent"](OBS, TRUTH, (), {"path": "x"}).status == "SATISFIED"
    assert (
        CHECKS["request_field_equals"](OBS, TRUTH, (), {"path": "x", "value": None}).status
        == "NOT_OBSERVABLE"
    )
    assert CHECKS["request_count_at_most"](OBS, TRUTH, (), {"n": 0}).status == "SATISFIED"


@pytest.mark.parametrize(
    "actual,expected,status",
    [
        (True, 1, "CONTRADICTED"),
        ({"x": [False]}, {"x": [0]}, "CONTRADICTED"),
        (1, 1.0, "SATISFIED"),
    ],
)
def test_request_json_equality(actual: JsonValue, expected: JsonValue, status: Status) -> None:
    assert (
        CHECKS["request_field_equals"](
            OBS, TRUTH, (request({"x": actual}),), {"path": "x", "value": expected}
        ).status
        == status
    )


def test_finish_evidence_names_value_surface_source_and_truth() -> None:
    obs = replace(OBS, finish=ObservedFinish("stop", "stop", "primary", "choices[0].finish_reason"))
    evidence = CHECKS["finish_is"](obs, TRUTH, (), {"value": "length"}).evidence
    assert 'finish.value="stop" (primary: choices[0].finish_reason)' in evidence
    assert 'truth.finish="length"' in evidence


@pytest.mark.parametrize(
    "path", sorted((REPO / "suite/scenarios").rglob("*.json")), ids=lambda path: path.stem
)
def test_committed_scenario_checks_and_args_are_supported(path: Path) -> None:
    for requirement in load_scenario(path).requirements:
        assert requirement.check in CHECKS
        CHECKS[requirement.check](OBS, TRUTH, (), requirement.args)


@pytest.mark.parametrize("surface,status", [("primary", "NOT_OBSERVABLE"), ("raw", "CONTRADICTED")])
def test_returned_error_finish_is_an_error_signal_only_on_primary(
    surface: Surface, status: Status
) -> None:
    obs = replace(OBS, finish=ObservedFinish("error", "error", surface, "finish_reason"))
    assert CHECKS["outcome_is_error"](obs, TRUTH, (), {}).status == status


@pytest.mark.parametrize("field", FIELDS)
def test_null_truth_for_each_usage_field(field: str) -> None:
    truth = replace(TRUTH, usage=replace(TRUTH.usage, **{field: None}))
    for surface in ("primary", "absent"):
        obs = usage(**{field: None}, surface={**dict.fromkeys(FIELDS, "primary"), field: surface})
        assert (
            CHECKS["usage_matches_truth"](obs, truth, (), {"fields": [field]}).status == "SATISFIED"
        )
    assert (
        CHECKS["usage_matches_truth"](usage(**{field: 0}), truth, (), {"fields": [field]}).status
        == "CONTRADICTED"
    )


def test_null_truth_still_accepts_an_explicit_alternative() -> None:
    truth = replace(
        TRUTH, usage=replace(TRUTH.usage, output=None, alternatives={"output": {"documented": 5}})
    )
    assert (
        CHECKS["usage_matches_truth"](OBS, truth, (), {"fields": ["output"]}).status == "SATISFIED"
    )


@pytest.mark.parametrize("surface", ["primary", "raw", "absent"])
@pytest.mark.parametrize(
    "raw,expected,status",
    [
        ("wiretruth_unknown_reason", "wiretruth_unknown_reason", "SATISFIED"),
        ("stop", "wiretruth_unknown_reason", "CONTRADICTED"),
        ("", "wiretruth_unknown_reason", "CONTRADICTED"),
        (None, "wiretruth_unknown_reason", "NOT_OBSERVABLE"),
        (None, None, "SATISFIED"),
        ("stop", None, "CONTRADICTED"),
        ("", None, "CONTRADICTED"),
    ],
)
def test_raw_finish_compares_on_every_surface(surface, raw, expected, status) -> None:
    obs = replace(OBS, finish=ObservedFinish("other", raw, surface, "finish_reason"))
    truth = replace(TRUTH, raw_finish=expected)
    result = CHECKS["raw_finish_matches_truth"](obs, truth, (), {})
    assert result.status == status
    assert f"finish.raw={json.dumps(raw)}" in result.evidence
    assert f"truth.raw_finish={json.dumps(expected)}" in result.evidence


def test_absent_raw_finish_matches_null_truth() -> None:
    obs = replace(OBS, finish=None)
    truth = replace(TRUTH, raw_finish=None)
    assert CHECKS["raw_finish_matches_truth"](obs, truth, (), {}).status == "SATISFIED"
