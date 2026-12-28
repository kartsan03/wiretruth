# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html). Fixture, scenario and result formats are versioned
separately (`wiretruth.fixture/v1`, …).

The **Results** section lists grade changes for tested libraries (for example, a library release that fixes a
finding).

## [Unreleased]

### Added
- The site has a [Fixed upstream](https://kartsan03.github.io/wiretruth/fixed.html) page, generated from
  `results/`. It lists a bug only when the grade improves between two consecutive runs and the release with the fix
  arrives between them. The README and the site's front page link to it.
- The site has a [Replay](https://kartsan03.github.io/wiretruth/replay.html) page. It plays a stream that ends without
  its finish signal, event by event, and shows what each SDK told its caller on the first and the newest version
  tested, with the upstream fix.
- `results/upstream.json` entries can say who reported the bug first (`found_by`).
- Site pages have a description and a preview image for links shared elsewhere.

### Results
- any-llm 1.59.3: 93 PASS, 1 LOSSY, 5 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/any-llm/1.59.3.json](results/any-llm/1.59.3.json)). No grade changes from 1.59.2.
- litellm 1.115.1: 91 PASS, 8 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.115.1.json](results/litellm/1.115.1.json)). No grade changes from 1.114.2.
- openai-python 3.76.1: 47 PASS, 3 LOSSY and 50 UNSUPPORTED of 100 cells
  ([results/openai-python/3.76.1.json](results/openai-python/3.76.1.json)). No grade changes from 3.74.1.
- pydantic-ai 2.84.0: 77 PASS, 6 LOSSY, 2 WRONG and 15 UNSUPPORTED of 100 cells
  ([results/pydantic-ai/2.84.0.json](results/pydantic-ai/2.84.0.json)). No grade changes from 2.83.0.
- tanstack-ai 1.16.0: 51 PASS, 1 LOSSY and 48 UNSUPPORTED of 100 cells
  ([results/tanstack-ai/1.16.0.json](results/tanstack-ai/1.16.0.json)). No grade changes from 1.15.0.
- vercel-ai 7.1.21: 84 PASS and 16 UNSUPPORTED of 100 cells
  ([results/vercel-ai/7.1.21.json](results/vercel-ai/7.1.21.json)). No grade changes from 7.1.16.

## [0.7.0] - 2026-12-21

### Added
- An `upstream` job compares `results/upstream.json` with the linked issues, pull requests and committed results,
  weekly and when results change on main. Its summary lists entries to check. It never edits a status.

### Changed
- Replay serves Gemini recordings under `/v1/models/` as well as `/v1beta/models/`, because google-genai 3.x calls
  the same methods with the same bodies there. The weekly job no longer holds google-genai below 3.
- Weekly results PRs list what needs review first, then fixed cells and routine upgrades. The job moves
  version-pinned source links in shim manifests when the linked text is unchanged, and doesn't open a second PR
  when an open one already has the same pins, grades and requirement statuses.
- `request.max-tokens-ollama-openai` accepts the output limit as `max_tokens` or `max_completion_tokens`. Ollama's
  OpenAI-compatible endpoint applies both since v0.40.23
  ([ollama/ollama#20513](https://github.com/ollama/ollama/pull/20513)); before that it ignored
  `max_completion_tokens`. The new `request_field_any_equals` check reads the request.
- The README opens with a truncation example, explains coverage and links directly to the live matrix.
  Weekly results PRs no longer request a screenshot refresh.
- `docs/validation.md`: the LiteLLM [#46542](https://github.com/BerriAI/litellm/issues/46542) row now includes
  the `gemini` cell, fixed by [#53187](https://github.com/BerriAI/litellm/pull/53187) in 1.112.0 (PASS in the
  1.112.2 results).
- Upstream tracking: LiteLLM [#33678](https://github.com/BerriAI/litellm/issues/33678) is `released` since 1.111.0.
  Its cell stays WRONG because of [#46543](https://github.com/BerriAI/litellm/issues/46543), now `confirmed`.

### Results
- any-llm 1.59.2: 93 PASS, 1 LOSSY, 5 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/any-llm/1.59.2.json](results/any-llm/1.59.2.json)). Grade changes from 1.57.0:
  `request.max-tokens-ollama-openai` over `ollama-openai` WRONG → PASS, because the scenario changed (see above).
  any-llm sends the same request, and Ollama before v0.40.23 still ignores its limit.
- litellm 1.114.2: 91 PASS, 8 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.114.2.json](results/litellm/1.114.2.json)). No grade changes from 1.112.2.
- openai-python 3.74.1: 47 PASS, 3 LOSSY and 50 UNSUPPORTED of 100 cells
  ([results/openai-python/3.74.1.json](results/openai-python/3.74.1.json)). No grade changes from 3.65.0.
- pydantic-ai 2.83.0: 77 PASS, 6 LOSSY, 2 WRONG and 15 UNSUPPORTED of 100 cells
  ([results/pydantic-ai/2.83.0.json](results/pydantic-ai/2.83.0.json)). No grade changes from 2.79.0.
- tanstack-ai 1.15.0: 51 PASS, 1 LOSSY and 48 UNSUPPORTED of 100 cells
  ([results/tanstack-ai/1.15.0.json](results/tanstack-ai/1.15.0.json)). No grade changes from 1.11.0.
- vercel-ai 7.1.16: 84 PASS and 16 UNSUPPORTED of 100 cells
  ([results/vercel-ai/7.1.16.json](results/vercel-ai/7.1.16.json)). No grade changes from 7.1.1.
- any-llm 1.57.0: 92 PASS, 1 LOSSY, 6 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/any-llm/1.57.0.json](results/any-llm/1.57.0.json)). No grade changes from 1.55.0.
- litellm 1.112.2: 91 PASS, 8 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.112.2.json](results/litellm/1.112.2.json)). Grade changes from 1.111.1:
  `stream.missing-finish` over `gemini` WRONG → PASS ([upstream](https://github.com/BerriAI/litellm/issues/46542)).
- openai-python 3.65.0: 47 PASS, 3 LOSSY and 50 UNSUPPORTED of 100 cells
  ([results/openai-python/3.65.0.json](results/openai-python/3.65.0.json)). No grade changes from 3.60.0.
- pydantic-ai 2.79.0: 77 PASS, 6 LOSSY, 2 WRONG and 15 UNSUPPORTED of 100 cells
  ([results/pydantic-ai/2.79.0.json](results/pydantic-ai/2.79.0.json)). No grade changes from 2.77.0.
- tanstack-ai 1.11.0: 51 PASS, 1 LOSSY and 48 UNSUPPORTED of 100 cells
  ([results/tanstack-ai/1.11.0.json](results/tanstack-ai/1.11.0.json)). No grade changes from 1.8.0.
- vercel-ai 7.1.1: 84 PASS and 16 UNSUPPORTED of 100 cells
  ([results/vercel-ai/7.1.1.json](results/vercel-ai/7.1.1.json)). No grade changes from 7.0.184.

## [0.6.0] - 2026-11-29

### Changed
- README: a shorter opening and Quickstart. The Quickstart sample is now a current any-llm run on one API instead of
  a full 100-cell run of an older release, and the per-library API coverage moved to a link to `shims/README.md`.
- README: the spantruth entry links the joint page on dropped streams, which shows wiretruth and spantruth results
  for the same responses (#82).
- `stream.error-midstream` now requires the provider's error, as its requirement text says, not just any error
  (#107). `outcome_is_error` takes an optional `match_truth_message` argument: the error message must contain the
  fixture's `truth.error.message`, trimmed and ignoring case. An error without it is LOSSY, as for an unlisted
  category. Libraries that wrap the error pass when they quote the provider's text. `wiretruth lint` rejects a
  fixture without `truth.error.message` for a requirement that sets the argument.
- `docs/validation.md`: three more fixed bugs found by wiretruth, any-llm
  [#1637](https://github.com/mozilla-ai/any-llm/issues/1637) and pydantic-ai
  [#10382](https://github.com/pydantic/pydantic-ai/issues/10382) and
  [#14120](https://github.com/pydantic/pydantic-ai/issues/14120), with their before and after results.

### Results
- any-llm 1.55.0: 92 PASS, 1 LOSSY, 6 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/any-llm/1.55.0.json](results/any-llm/1.55.0.json)). Grade changes from 1.53.1: `stream.missing-finish`
  over `anthropic` LOSSY → PASS ([upstream](https://github.com/mozilla-ai/any-llm/issues/1637));
  `stream.missing-finish` over `gemini` LOSSY → PASS
  ([upstream](https://github.com/mozilla-ai/any-llm/issues/1637)); `stream.missing-finish` over `ollama` LOSSY →
  PASS ([upstream](https://github.com/mozilla-ai/any-llm/issues/1637)); `stream.missing-finish` over `ollama-openai`
  LOSSY → PASS ([upstream](https://github.com/mozilla-ai/any-llm/issues/1637)); `stream.missing-finish` over
  `openai-chat` LOSSY → PASS ([upstream](https://github.com/mozilla-ai/any-llm/issues/1637)).
- litellm 1.111.1: 90 PASS, 9 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.111.1.json](results/litellm/1.111.1.json)). No grade changes from 1.110.2.
- openai-python 3.60.0: 47 PASS, 3 LOSSY and 50 UNSUPPORTED of 100 cells
  ([results/openai-python/3.60.0.json](results/openai-python/3.60.0.json)). No grade changes from 3.57.0.
- pydantic-ai 2.77.0: 77 PASS, 6 LOSSY, 2 WRONG and 15 UNSUPPORTED of 100 cells
  ([results/pydantic-ai/2.77.0.json](results/pydantic-ai/2.77.0.json)). Grade changes from 2.71.0:
  `stream.missing-finish` over `anthropic` WRONG → PASS
  ([upstream](https://github.com/pydantic/pydantic-ai/issues/10382)); `stream.missing-finish` over `gemini` WRONG →
  PASS ([upstream](https://github.com/pydantic/pydantic-ai/issues/10382)); `stream.missing-finish` over
  `openai-responses` WRONG → PASS ([upstream](https://github.com/pydantic/pydantic-ai/issues/10382));
  `truncation.tool-call-args` over `openai-chat` LOSSY → PASS
  ([upstream](https://github.com/pydantic/pydantic-ai/issues/14120)); `truncation.tool-call-args` over
  `openai-responses` LOSSY → PASS ([upstream](https://github.com/pydantic/pydantic-ai/issues/14120));
  `truncation.tool-call-args-stream` over `anthropic` LOSSY → PASS
  ([upstream](https://github.com/pydantic/pydantic-ai/issues/14120)); `truncation.tool-call-args-stream` over
  `openai-chat` LOSSY → PASS ([upstream](https://github.com/pydantic/pydantic-ai/issues/14120));
  `truncation.tool-call-args-stream` over `openai-responses` LOSSY → PASS
  ([upstream](https://github.com/pydantic/pydantic-ai/issues/14120)).
- tanstack-ai 1.8.0: 51 PASS, 1 LOSSY and 48 UNSUPPORTED of 100 cells
  ([results/tanstack-ai/1.8.0.json](results/tanstack-ai/1.8.0.json)), regraded with the stricter
  `stream.error-midstream` check: the `gemini` cell moves PASS → LOSSY. The caller gets TanStack's own
  end-of-stream error, not Google's: `@google/genai` still drops the provider's error event
  ([upstream](https://github.com/googleapis/js-genai/issues/2087)). Every other library's newest results keep their
  grades under the new check.
- vercel-ai 7.0.184: 84 PASS and 16 UNSUPPORTED of 100 cells
  ([results/vercel-ai/7.0.184.json](results/vercel-ai/7.0.184.json)). No grade changes from 7.0.179.

## [0.5.0] - 2026-11-21

### Added
- `docs/writing-a-shim.md`: how to write a shim, with the rules, the environment, a complete example on the ollama
  Python client, local testing and submitting. `shims/README.md`, the README, CONTRIBUTING and the new-library form
  link it.
- OpenAI Python SDK (`openai`) 3.52.0 shim for OpenAI Chat Completions and Responses and OpenAI-compatible Ollama.
  Native Ollama, Gemini GenerateContent and Anthropic Messages are other APIs, so those cells are UNSUPPORTED.
- `docs/faq.md` and `docs/disclosure.md` (when findings are reported upstream, what each `upstream.json` status
  means, documented behavior, grade disputes). The README, `docs/index.md` and the site's method page link them.
- README sections: reproducing a cell with plain library code, how it works, fixture provenance, and disclosure.
- Discussions, linked from the issue chooser as "Question or idea".

### Changed
- The README "Why" example is now `truncation.structured-output` on OpenAI Responses, from each library's newest
  results, with each row linked to its results file.
- CONTRIBUTING covers disputing a grade, adding a library and adding a scenario, and lists every CI check.
- SECURITY.md: a security-relevant finding in a tested library keeps its results off `main` until a fix ships or
  90 days pass.
- The pydantic-ai shim maps `ModelRequestRejectedError` (pydantic-ai 2.69.0 and later refuse some calls before
  sending them) to the `validation` error category, so a refused call is graded like any other validation error.

### Results
- any-llm 1.53.1: 87 PASS, 6 LOSSY, 6 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/any-llm/1.53.1.json](results/any-llm/1.53.1.json)). No grade changes from 1.51.0.
- litellm 1.110.2: 90 PASS, 9 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.110.2.json](results/litellm/1.110.2.json)). No grade changes from 1.109.1.
- openai-python 3.57.0: 47 PASS, 3 LOSSY and 50 UNSUPPORTED of 100 cells
  ([results/openai-python/3.57.0.json](results/openai-python/3.57.0.json)). No grade changes from 3.52.0.
- pydantic-ai 2.71.0: 69 PASS, 11 LOSSY, 5 WRONG and 15 UNSUPPORTED of 100 cells
  ([results/pydantic-ai/2.71.0.json](results/pydantic-ai/2.71.0.json)). Grade changes from 2.68.0:
  `request.max-tokens-ollama-openai` over `ollama-openai` WRONG → PASS: since
  [#12552](https://github.com/pydantic/pydantic-ai/pull/12552) (2.69.0) pydantic-ai sends Ollama's limit as
  `max_tokens`, which Ollama reads ([upstream](https://github.com/ollama/ollama/issues/7125)).
- tanstack-ai 1.8.0: 52 PASS and 48 UNSUPPORTED of 100 cells
  ([results/tanstack-ai/1.8.0.json](results/tanstack-ai/1.8.0.json)). Grade changes from 1.4.0:
  `stream.missing-finish` over `gemini` LOSSY → PASS ([upstream](https://github.com/TanStack/ai/issues/2130), fixed
  by [#2124](https://github.com/TanStack/ai/pull/2124) in `@tanstack/ai-gemini` 1.2.3), and `stream.error-midstream`
  over `gemini` WRONG → PASS through the same end-of-stream error: `@google/genai` 2.30.0 still drops the provider's
  error event ([upstream](https://github.com/googleapis/js-genai/issues/2087)).
- vercel-ai 7.0.179: 84 PASS and 16 UNSUPPORTED of 100 cells
  ([results/vercel-ai/7.0.179.json](results/vercel-ai/7.0.179.json)). No grade changes from 7.0.173.
- OpenAI Python SDK 3.52.0: 47 PASS, 3 LOSSY and 50 UNSUPPORTED of 100 cells. A Chat Completions stream that ends
  without its finish chunk ends like a complete one (`stream.missing-finish` on OpenAI Chat and OpenAI-compatible
  Ollama), and `responses.parse()` raises a validation error, without a finish, on a response cut at the token
  limit (`truncation.structured-output` on Responses,
  [upstream](https://github.com/openai/openai-python/issues/2486)).
- any-llm 1.51.0: 87 PASS, 6 LOSSY, 6 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/any-llm/1.51.0.json](results/any-llm/1.51.0.json)). No grade changes from 1.50.0.
- litellm 1.109.1 with `openai` 3.51.0: 90 PASS, 9 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.109.1.json](results/litellm/1.109.1.json)). No grade changes.
- pydantic-ai 2.68.0 with `openai` 3.51.0: 68 PASS, 11 LOSSY, 6 WRONG and 15 UNSUPPORTED of 100 cells
  ([results/pydantic-ai/2.68.0.json](results/pydantic-ai/2.68.0.json)). No grade changes.
- vercel-ai 7.0.173: 84 PASS and 16 UNSUPPORTED of 100 cells
  ([results/vercel-ai/7.0.173.json](results/vercel-ai/7.0.173.json)). No grade changes from 7.0.171.

## [0.4.0] - 2026-11-13

### Added
- `wiretruth lint` checks that each stored PASS, LOSSY or WRONG grade follows from the cell's MUST statuses, and
  reports duplicate requirement ids, repeated cells, `upstream.json` entries whose library has no results and
  `released` entries without `fixed_in`. It also checks the built-in reference and liar shim manifests.
- `wiretruth site` builds a static HTML results site from committed results and suite data.
- The results site is published to https://kartsan03.github.io/wiretruth/ on every push to main and serves
  the JSON schemas at their `$id` URLs.
- A weekly workflow runs every library shim against its latest releases and opens a pull request with the new
  results files, version pins, `Results` entries and grade changes. A pull request with a new WRONG, CRASH or HANG
  cell that has no upstream report is labelled `blocked`; a release that can't be graded keeps its pin and is
  listed instead.

### Changed
- The TanStack AI shim pins `@tanstack/ai` 1.4.0, `@tanstack/ai-ollama` 1.1.1, `@tanstack/ai-gemini` 1.2.2,
  `@tanstack/ai-anthropic` 1.1.1 and `@tanstack/ai-openai` 1.1.1.
- `truncation.text`, `truncation.text-stream` and `truncation.structured-output` send their base prompts on
  `openai-chat` too, and their `openai-chat` fixtures are recorded again on those prompts (`gpt-6-luna`,
  2026-11-10). The first recordings stay as `@2026-10-07` variants, which no cell uses.
- `results/upstream.json`: [BerriAI/litellm#33678](https://github.com/BerriAI/litellm/issues/33678) is
  `fix-merged` ([#49183](https://github.com/BerriAI/litellm/pull/49183), not in a release yet). The LiteLLM
  `tools.parallel-calls-stream` cell over `ollama` stays WRONG until
  [BerriAI/litellm#46543](https://github.com/BerriAI/litellm/issues/46543) is fixed too.
- The results site index no longer shows a suite version; each results file keeps its `suite_version`.
- The README links the results matrix for each library's grades instead of listing their counts.
- `results/upstream.json` links the upstream reports for 17 LOSSY cells:
  [mozilla-ai/any-llm#1637](https://github.com/mozilla-ai/any-llm/issues/1637) and
  [TanStack/ai#2130](https://github.com/TanStack/ai/issues/2130) (a stream that ends before its terminal signal
  returns normally), and [pydantic/pydantic-ai#12399](https://github.com/pydantic/pydantic-ai/issues/12399) for
  truncated structured output and, in a comment there, truncated tool-call arguments.
- The LiteLLM shim pins `litellm` 1.109.1 and `openai` 3.50.0.
- `results/upstream.json`: [BerriAI/litellm#46542](https://github.com/BerriAI/litellm/issues/46542) is `released`
  for four providers ([#47665](https://github.com/BerriAI/litellm/pull/47665), 1.109.0); its `gemini` cell stays
  `reported`. [TanStack/ai#2130](https://github.com/TanStack/ai/issues/2130) links the open fix
  [#2124](https://github.com/TanStack/ai/pull/2124).
- The pydantic-ai shim reports `OutputTokenLimitExceeded` as a truncation error, also when the validation error of
  the cut-off output is its cause.
- `results/upstream.json`: [pydantic/pydantic-ai#12399](https://github.com/pydantic/pydantic-ai/issues/12399) is
  `released` for `truncation.structured-output` ([#12407](https://github.com/pydantic/pydantic-ai/pull/12407),
  2.68.0). Its forced-tool and tool-call cells keep their status: 2.68.0 still ends them in
  `UnexpectedModelBehavior`.

### Results
- any-llm 1.50.0: 87 PASS, 6 LOSSY, 6 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/any-llm/1.50.0.json](results/any-llm/1.50.0.json)). No grade changes from 1.40.2.
- litellm 1.109.1: 90 PASS, 9 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.109.1.json](results/litellm/1.109.1.json)). No grade changes from 1.109.0.
- pydantic-ai 2.68.0: 68 PASS, 11 LOSSY, 6 WRONG and 15 UNSUPPORTED of 100 cells
  ([results/pydantic-ai/2.68.0.json](results/pydantic-ai/2.68.0.json)). `truncation.structured-output` over
  `anthropic`, `gemini`, `ollama-openai`, `openai-chat` and `openai-responses` moves LOSSY → PASS: structured output
  cut off at the token limit now raises `OutputTokenLimitExceeded` instead of failing after retries
  ([pydantic/pydantic-ai#12399](https://github.com/pydantic/pydantic-ai/issues/12399),
  [#12407](https://github.com/pydantic/pydantic-ai/pull/12407)). The forced-tool and tool-call truncation cells stay
  LOSSY. [2.61.0 results](results/pydantic-ai/2.61.0.json) retain the earlier grades.
- tanstack-ai 1.4.0 with `@tanstack/ai-gemini` 1.2.2: 50 PASS, 1 LOSSY, 1 WRONG and 48 UNSUPPORTED of 100 cells
  ([results/tanstack-ai/1.4.0.json](results/tanstack-ai/1.4.0.json), rewritten). No grade changes from the 1.4.0
  run with `@tanstack/ai-gemini` 1.2.1.
- vercel-ai 7.0.171: 84 PASS and 16 UNSUPPORTED of 100 cells
  ([results/vercel-ai/7.0.171.json](results/vercel-ai/7.0.171.json)). No grade changes from 7.0.153.
- LiteLLM 1.109.0: 90 PASS, 9 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.109.0.json](results/litellm/1.109.0.json)). `stream.missing-finish` over `anthropic`,
  `ollama`, `ollama-openai` and `openai-chat` moves WRONG → PASS: a stream that ends without a finish reason now
  raises instead of finishing as `stop` ([BerriAI/litellm#46542](https://github.com/BerriAI/litellm/issues/46542),
  [#47665](https://github.com/BerriAI/litellm/pull/47665)). Over `gemini` it stays WRONG: LiteLLM's Gemini parser
  sets `stop` on every chunk without `finishReason`. Native Ollama calls no longer send `POST /api/show` first, so
  SHOULD `one-request` on `request.no-injected-options` is met, with no grade change.
  [1.105.5 results](results/litellm/1.105.5.json) retain the earlier grades.
- TanStack AI 1.4.0: 50 PASS, 1 LOSSY, 1 WRONG and 48 UNSUPPORTED of 100 cells
  ([results/tanstack-ai/1.4.0.json](results/tanstack-ai/1.4.0.json)). `truncation.text-stream` over `ollama` moves
  WRONG → PASS: a stream cut off by `done_reason: "length"` now finishes as `length`
  ([TanStack/ai#1852](https://github.com/TanStack/ai/issues/1852), [#2077](https://github.com/TanStack/ai/pull/2077),
  `@tanstack/ai-ollama` 1.1.1). `stream.missing-finish` over `anthropic` moves LOSSY → PASS: a stream that ends
  before a stop reason now reports an incomplete stream ([TanStack/ai#2042](https://github.com/TanStack/ai/pull/2042),
  `@tanstack/ai-anthropic` 1.1.1). Truncated `gemini` and `openai-responses` streams now report usage, which meets
  the SHOULD usage requirement ([TanStack/ai#1974](https://github.com/TanStack/ai/pull/1974)).
  [1.0.0 results](results/tanstack-ai/1.0.0.json) retain the earlier grades.

## [0.3.0] - 2026-11-09

### Added
- Validation page with committed grades before and after upstream bug fixes and links to the reproducing fixtures.
- Recorder warm-up for cached prompts: a scenario with `"recording": {"warm_up": true}` sends its request twice
  and keeps the second response. `usage.cached-tokens` adds OpenAI Chat Completions and OpenAI Responses, and
  `usage.reasoning-tokens` adds both OpenAI APIs and Anthropic.
- TanStack AI 1.0.0 shim for OpenAI Chat Completions and Responses, native and OpenAI-compatible Ollama, Gemini
  GenerateContent and Anthropic Messages. Its `chat()` always requests a streamed response, so the non-streamed
  fixtures are UNSUPPORTED.
- JavaScript shim runtime with lockfile-cached npm builds and installed-package reporting, plus a Vercel AI SDK
  7.0.153 shim for OpenAI Chat Completions and Responses, OpenAI-compatible Ollama, Gemini GenerateContent and
  Anthropic Messages. It reads the `interrupted` finish reason (`ai` 7.0.149 and later) as a stream that did not
  complete.
- pydantic-ai 2.61.0 shim for OpenAI Chat Completions and Responses, OpenAI-compatible Ollama,
  Gemini GenerateContent and Anthropic Messages.
- LiteLLM 1.105.5 shim for OpenAI Chat Completions and Responses, native and OpenAI-compatible Ollama,
  Gemini GenerateContent and Anthropic Messages.

### Changed
- The any-llm shim pins any-llm-sdk 1.40.2.

### Fixed
- Derived-fixture examples include `--replace` so they regenerate committed fixtures.
- The partial tool-call arguments check rejects a complete parsed call that matches no call on the wire, so an
  invented extra call no longer passes `truncation.tool-call-args` or `truncation.tool-call-args-stream`.
- Native Ollama cells no longer grade HARNESS when the library also sends a `POST /api/show` model lookup. The
  lookup stays in the request log and counts toward request limits.

### Results
- The five new usage cells (`usage.cached-tokens` over both OpenAI APIs; `usage.reasoning-tokens` over both
  OpenAI APIs and Anthropic) pass on any-llm, LiteLLM, pydantic-ai and the Vercel AI SDK. any-llm passes the
  Anthropic reasoning cell with a note: it doesn't expose the thinking-token count. On TanStack AI they are
  UNSUPPORTED, like its other non-streamed cells.
- any-llm 1.40.2: 87 PASS, 6 LOSSY, 6 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/any-llm/1.40.2.json](results/any-llm/1.40.2.json)), the same grades as 1.38.0 on the cells both share. Since 1.33.0,
  `finish.unknown-value` over `openai-chat` and `ollama-openai` moves WRONG → PASS: unfamiliar finish strings survive
  validation ([mozilla-ai/any-llm#1504](https://github.com/mozilla-ai/any-llm/pull/1504), 1.38.0).
  `tools.parallel-calls` and `tools.parallel-calls-stream` over `gemini` move WRONG → PASS: wire tool-call ids are
  preserved ([mozilla-ai/any-llm#1514](https://github.com/mozilla-ai/any-llm/pull/1514), 1.38.0).
- LiteLLM 1.105.5, the second library: 86 PASS, 13 WRONG and 1 UNSUPPORTED of 100 cells
  ([results/litellm/1.105.5.json](results/litellm/1.105.5.json)). All 14 `openai-responses` cells pass. WRONG on
  `finish.unknown-value` over the five Chat-style APIs: an unfamiliar finish value is reported as `stop`, a fallback
  LiteLLM adds on purpose ([BerriAI/litellm#21348](https://github.com/BerriAI/litellm/issues/21348)). WRONG on
  `stream.missing-finish` over the same five: a stream that ends without any finish reason is reported as `stop`
  ([BerriAI/litellm#46542](https://github.com/BerriAI/litellm/issues/46542)). WRONG on `tools.parallel-calls` and
  `tools.parallel-calls-stream` over `gemini`: the first tool-call id carries an appended thought signature
  ([BerriAI/litellm#37849](https://github.com/BerriAI/litellm/issues/37849)). WRONG on `tools.parallel-calls-stream`
  over `ollama`: both streamed calls arrive with index 0, and their ids are replaced with UUIDs
  ([BerriAI/litellm#33678](https://github.com/BerriAI/litellm/issues/33678),
  [BerriAI/litellm#46543](https://github.com/BerriAI/litellm/issues/46543)). UNSUPPORTED on
  `truncation.structured-output-forced-tool`: LiteLLM's structured output uses native JSON output there. LiteLLM
  1.106.0 through 1.106.4 are not graded: without the `mcp` extra, every tool call and every `responses()` call raises
  `ModuleNotFoundError` before sending a request
  ([BerriAI/litellm#46045](https://github.com/BerriAI/litellm/issues/46045)).
- pydantic-ai 2.61.0, the third library: 63 PASS, 16 LOSSY, 6 WRONG and 15 UNSUPPORTED of 100 cells
  ([results/pydantic-ai/2.61.0.json](results/pydantic-ai/2.61.0.json)). WRONG on `stream.missing-finish` over
  `openai-responses`, `anthropic` and `gemini`: a stream that ends before the provider's final event gives a response
  with state `complete` ([pydantic/pydantic-ai#10382](https://github.com/pydantic/pydantic-ai/issues/10382)); over
  `openai-chat` and `ollama-openai` it reports `stop`, a documented default with an opt-in strict mode
  ([pydantic/pydantic-ai#6610](https://github.com/pydantic/pydantic-ai/issues/6610)). WRONG on
  `request.max-tokens-ollama-openai`: Ollama's OpenAI-compatible endpoint ignores the `max_completion_tokens` field
  that pydantic-ai sends ([ollama/ollama#7125](https://github.com/ollama/ollama/issues/7125)). LOSSY on
  `finish.unknown-value` over five APIs: the response is kept, with no finish reason and the provider's value in
  `provider_details`. Over `openai-chat` and `ollama-openai` that moves WRONG → LOSSY in 2.61.0, which no longer
  raises on the value ([pydantic/pydantic-ai#7816](https://github.com/pydantic/pydantic-ai/issues/7816),
  [#11119](https://github.com/pydantic/pydantic-ai/pull/11119)); [2.56.0 results](results/pydantic-ai/2.56.0.json)
  retain the earlier grade. LOSSY on the 11 truncated structured-output and tool-call cells: pydantic-ai retries, then
  raises a generic error, and the `length` finish is only in the messages that `capture_run_messages()` keeps.
  UNSUPPORTED on native `ollama`: pydantic-ai's Ollama model uses only the OpenAI-compatible API.
- Vercel AI SDK 7.0.153, the first JavaScript library: 84 PASS and 16 UNSUPPORTED of 100 cells
  ([results/vercel-ai/7.0.153.json](results/vercel-ai/7.0.153.json)): every supported cell passes.
  `stream.missing-finish` over `openai-chat`, `openai-responses`, `anthropic` and `gemini` moves WRONG → PASS: a stream
  that ends before the provider's final event now finishes as `interrupted`
  ([vercel/ai#23449](https://github.com/vercel/ai/issues/23449), [#23814](https://github.com/vercel/ai/pull/23814)).
  `stream.error-midstream` over `gemini` moved WRONG → PASS in `@ai-sdk/google` 4.0.99, which surfaces in-stream
  errors ([vercel/ai#23450](https://github.com/vercel/ai/issues/23450), [#23459](https://github.com/vercel/ai/pull/23459)).
  [7.0.142](results/vercel-ai/7.0.142.json) and [7.0.146](results/vercel-ai/7.0.146.json) results retain the earlier
  grades. UNSUPPORTED on native `ollama` (no first-party provider) and on `truncation.structured-output-forced-tool`
  (current Claude models get native structured output).
- TanStack AI 1.0.0, the second JavaScript library: 48 PASS, 2 LOSSY, 2 WRONG and 48 UNSUPPORTED of 100 cells
  ([results/tanstack-ai/1.0.0.json](results/tanstack-ai/1.0.0.json)). `truncation.tool-call-args-stream` over
  `openai-chat` moves WRONG → PASS: a tool call cut off by the token limit now finishes as `length`, and the agent loop
  no longer sends the request again ([TanStack/ai#1853](https://github.com/TanStack/ai/issues/1853),
  [#1874](https://github.com/TanStack/ai/pull/1874)); [0.71.0 results](results/tanstack-ai/0.71.0.json) retain the
  earlier grade. WRONG on `stream.error-midstream` over `gemini`: `@google/genai` drops an error sent as a stream
  event, so the partial answer ends like a complete one
  ([googleapis/js-genai#2087](https://github.com/googleapis/js-genai/issues/2087)). WRONG on `truncation.text-stream`
  over `ollama`: a stream cut off by `done_reason: "length"` finishes as `stop`
  ([TanStack/ai#1852](https://github.com/TanStack/ai/issues/1852)). LOSSY on `stream.missing-finish` over `anthropic`
  and `gemini`: a stream that ends early gives no completion signal. UNSUPPORTED on every non-streamed fixture,
  because `chat()` always requests a streamed response, and on `truncation.structured-output-forced-tool`.

## [0.2.0] - 2026-10-13

### Added
- `wiretruth catalog` generates `docs/scenarios.md` from the suite data; CI fails when it is stale.
- Anthropic Messages provider for JSON and SSE, with truth extraction, transforms and shim mapping.
- Thirteen documented Anthropic fixtures and five derived stream/finish fixtures, with source links and assumptions.
- Cached-token usage and legacy forced-tool structured-output truncation scenarios.
- `gemini` GenerateContent support for JSON and SSE: recording, truth extraction, transforms and shim
  mapping, using `gemini-3.5-flash-lite` by default. Thinking usage includes thoughts and preserves the
  candidates-only alternative. Empty candidates and optional function-call ids are handled.
- Gemini scenario coverage (the tool-argument truncation scenarios stay off: a cut sends no call part), including `usage.reasoning-tokens`, with separate recording dispatches for
  plain and thinking calls. The any-llm shim uses its native Gemini provider and pins `google-genai`.
- Google `AQ.` credential detection, masked Gemini header and query credentials, and query-free fixture
  match paths for streamed GenerateContent requests.
- Gemini fixtures: nine scenarios recorded in CI against `gemini-3.5-flash-lite` (run
  [38381941285](https://github.com/kartsan03/wiretruth/actions/runs/38381941285)), `usage.reasoning-tokens` against
  `gemini-3.8-flash` (run [38381937993](https://github.com/kartsan03/wiretruth/actions/runs/38381937993)),
  `truncation.reasoning-only` on `gemini-3.5-flash-lite` at thinking level HIGH (run
  [38382529221](https://github.com/kartsan03/wiretruth/actions/runs/38382529221); `gemini-3.8-flash` answered 503
  three times), and five derived from them (missing finish, aborted stream, a 503 error frame mid-stream,
  unfamiliar finish value, UTF-8 split inside characters).
- `ollama` and `ollama-openai` support recording, truth extraction, lint, transforms and shim mapping,
  using `qwen3.5:0.8b` by default. Native streams record as NDJSON lines, with byte chunks for irregular
  framing or aborted responses. Both providers record without an API key.
- The record workflow installs a checksum-verified Ollama release, pulls the model and records against
  the local server, with a 40-minute timeout for Ollama jobs and the server log in the summary.
- `finish.stop-sequence` checks stop and text fidelity on both Ollama APIs. `request.no-injected-options`
  checks that a minimal native call leaves `options.num_ctx` unset. `request.max-tokens-ollama-openai`
  checks that the output limit is sent as `max_tokens`, the only field Ollama's OpenAI-compatible
  endpoint applies.
- Ollama fixtures: ten recorded per provider in CI against `qwen3.5:0.8b` (runs
  [38294709109](https://github.com/kartsan03/wiretruth/actions/runs/38294709109) and
  [38294739276](https://github.com/kartsan03/wiretruth/actions/runs/38294739276)), and nine derived from them
  (missing finish, aborted stream, native error line, unfamiliar finish value, UTF-8 split inside characters).
- Six scenarios for missing stream finishes (clean and aborted), errors during streams, unfamiliar finish
  values and UTF-8 text (unsplit and split inside characters). Eight derived fixtures cover the first four
  scenarios on `openai-chat` and `openai-responses`. `stream.utf8` is recorded in CI against `gpt-6-luna` on
  both providers, and `stream.utf8-split` re-chunks those recordings so that boundaries fall inside 2-, 3- and
  4-byte characters.
- `raw_finish_matches_truth` checks that the provider's raw finish value is preserved on any surface.
- `outcome_is_returned` checks that a library hands back a response that carried no error, instead of raising
  or returning an error for it.
- `wiretruth derive` creates derived fixtures with recomputed truth using six transforms: `cut_stream_after`,
  `strip_finish`, `inject_error_event`, `rechunk_inside_utf8`, `replace_finish_value` and `prepend_http_error`.
- `openai-responses` supports recording, truth extraction, lint and replay. The any-llm shim maps it through
  `any_llm.responses`. The truncated tool-argument scenarios (plain and streamed), reasoning-only truncation
  and parallel tool-call scenarios (plain and streamed) now list the provider.
- `openai-responses` fixtures for eight scenarios, recorded in CI against `gpt-6-luna`: text, streamed text and
  structured output cut by the token limit, cut tool-call arguments (plain and streamed), reasoning-only
  truncation, and parallel tool calls (plain and streamed).
- Nine `openai-chat` scenarios for truncated tool arguments, streamed usage, reasoning-only truncation,
  parallel tool calls, token-limit request fields and tools with default reasoning, with fixtures recorded in CI
  against `gpt-6-luna`.
- `wiretruth record --scenario` and `wiretruth run --scenario` accept comma-separated ids or globs, combine
  matches without duplicates, and reject any part that matches nothing.
- `wiretruth lint` reports unknown requirement check names, with the scenario path and requirement id.
- The any-llm shim maps tools, tool choice and stop sequences, and reads tool calls from results, streams and
  error completions.

### Changed
- `outcome_is_error` counts returned or yielded error objects, with the same category rule as raised errors.
- The any-llm shim reports no completion signal for Chat Completions streams, since iteration alone does not
  distinguish a complete stream from one that ends early.
- Truth extraction from an aborted byte body accepts an incomplete trailing UTF-8 sequence, while still
  rejecting invalid bytes elsewhere.
- The liar shim claims every stream completed, maps unfamiliar finishes to stop, and replaces the first
  non-ASCII text character with U+FFFD.
- The plain and streamed text truncation scenarios use an octopus prompt, and structured-output truncation
  uses Greek islands. An openai-chat override keeps the earlier calls its fixtures were recorded with; every
  other provider uses the current prompts.
- `no_complete_tool_call_from_partial_args` accepts visibly partial, unparsed calls; reporting parsed arguments
  where the wire carried partial arguments still contradicts. Truncation signalling is checked separately.
- `request_field_equals` contradicts a JSON request missing the required field, so omitted settings no longer
  grade as unobservable.
- `text_matches_truth` accepts reporting no text when the wire carried null or empty text, and rejects invented
  answer text in that case.

### Fixed
- Complete tool-call arguments with duplicate JSON keys no longer read as partial. Tool arguments and structured
  text use the last value for each duplicate key, as clients do, while retaining strict number and Unicode checks.

### Results
- any-llm 1.33.0: PASS on 16 of 18 `openai-chat` scenarios, 13 of 14 `openai-responses`, 11 of 15 `ollama`, 11
  of 14 `ollama-openai`, 12 of 16 `gemini` and 15 of 18 `anthropic`
  ([results/any-llm/1.33.0.json](results/any-llm/1.33.0.json)). LOSSY on `truncation.structured-output` over
  `openai-responses`: structured output raises a pydantic `ValidationError` on the cut-off JSON, with no sign that
  the token limit was hit, and without the partial text or usage.
- any-llm 1.33.0: WRONG on `finish.unknown-value` over `openai-chat`: a finish value outside OpenAI's five raises
  a pydantic `ValidationError`, so the caller loses a valid response. LOSSY on `stream.missing-finish` over
  `openai-chat`: Chat Completions streams give no completion signal, so nothing tells the caller that the
  stream ended early. The same two cells on `ollama-openai`, and LOSSY `stream.missing-finish` on `ollama`.
- any-llm 1.33.0 on Ollama, recorded with `qwen3.5:0.8b` on Ollama v0.40.3. WRONG on `tools.parallel-calls` and
  `tools.parallel-calls-stream` over `ollama`: the native provider generates UUIDs for tool calls because the
  `ollama` Python client has no field for the `call_*` ids Ollama sends
  ([ollama/ollama-python#667](https://github.com/ollama/ollama-python/issues/667)). WRONG on `finish.unknown-value`
  over `ollama`: an unfamiliar `done_reason` is reported as `stop`, a fallback any-llm documents in its code. WRONG on
  `request.max-tokens-ollama-openai`: the `openai` provider sends `max_completion_tokens`, which Ollama's
  OpenAI-compatible endpoint ignores ([ollama/ollama#7125](https://github.com/ollama/ollama/issues/7125)). That
  cell is tied to Ollama v0.40.3: it checks the request, so it stays WRONG until the scenario is retired.
- any-llm 1.33.0 on Gemini, recorded with `gemini-3.5-flash-lite` and `gemini-3.8-flash`. PASS on every
  token-usage scenario, including `usage.reasoning-tokens` (output includes thoughts) and the empty candidate in
  `truncation.reasoning-only`. WRONG on `tools.parallel-calls` and `tools.parallel-calls-stream`: the Gemini
  provider builds its own `call_{hash(name)}_{n}` ids and ignores the id Gemini sends
  ([mozilla-ai/any-llm#1472](https://github.com/mozilla-ai/any-llm/issues/1472)). WRONG on
  `finish.unknown-value`: a finish reason without an OpenAI counterpart is reported as `stop`, a fallback any-llm
  documents in its code. LOSSY on `stream.missing-finish`: no completion signal for streams.
- any-llm 1.33.0 on Anthropic, from documented fixtures (transcribed from Anthropic's docs, not recorded).
  WRONG on `finish.unknown-value`: an unfamiliar `stop_reason` is reported as `stop`, a fallback any-llm documents in
  its code (`stop_sequence` and `pause_turn` become `stop` the same way). LOSSY on `stream.missing-finish`: no
  completion signal for streams. UNSUPPORTED on `truncation.structured-output-forced-tool`: any-llm's structured
  output always uses native `output_config.format`.

## [0.1.0] - 2026-10-11

### Added
- `wiretruth run --lib NAME --write-results` writes `results/<library>/<version>.json`: each cell's grade,
  requirement evidence and observation, and every package installed in the library's environment. It requires
  a checkout clean outside `results/` and refuses HARNESS cells.
  `--check-against [FILE]` exits 1 if a grade or requirement status differs from a results file, by default the one
  for the library's version; package drift is a note. The conformance workflow checks each library against its
  committed results.
- `wiretruth run` prints a table of grades, scenarios by providers, then each cell's notes and a count per grade.
  Every requirement that isn't satisfied adds a note with its evidence, so a WRONG or LOSSY cell says why.
- `results/upstream.json` tracks findings reported to library maintainers. It's empty so far.
- A publish workflow builds the package on a version tag and publishes it to PyPI with trusted publishing.
- `wiretruth run --lib NAME` runs the library shim in `shims/*/NAME/` in its own virtual environment, built with
  uv from the manifest's exact pins and cached under `.wiretruth/envs/py/`. `wiretruth envs` lists the cached
  environments, `--build NAME` builds one ahead of an offline run, and `--prune` removes every environment that
  doesn't match a manifest's current pins, half-built ones included.
- The first library shim: any-llm 1.33.0 on `openai-chat`, plain and streamed, with structured output through a
  Pydantic model, the form any-llm's docs show.
- A conformance workflow runs each library shim against the suite with no network access except loopback,
  checks its grades, and keeps each cell's stderr as an artifact.
- `wiretruth run --shim PATH` grades a shim on every cell that has a fixture: one replay server and one shim
  process per cell, in parallel, with a 20 s timeout. It prints each cell's grade and notes, and keeps each cell's
  stderr under `.wiretruth/runs/`. The shim gets a fixed environment, so local API keys, base URLs and proxy
  settings never reach it. `--check-grades FILE` exits 1 if any grade or requirement status differs from the file.
  A library that returns or raises without its request reaching the replay server, through a wrong base URL for
  example, grades HARNESS, not as a finding about the library; a `validation` or `internal` error raised before
  the request is still graded.
- Two built-in shims test the suite in CI: `shims/reference`, a plain HTTP client that must pass every
  requirement, and `shims/liar`, which misreports on purpose and must match its expected grades.
- Requirement checks and pure cell grading, with evidence for each requirement and the detailed rules in
  `docs/grading.md`.
- Project scaffolding: package skeleton, CLI entry point, CI for lint, types and tests.
- Concepts guide (`docs/concepts.md`) and the first design decision records (`docs/adr/`).
- JSON Schemas (Draft 2020-12) for every format: scenarios, fixtures, call specs, observations, shim manifests,
  results, upstream tracking and bug classes, shipped in the package. Field reference: `docs/formats.md`.
- `wiretruth lint` validates everything under `suite/` and `results/` and checks the files against each other.
- Fixture variants are dated (`<scenario>@<date>.json`): an older recording kept for reference, which no cell
  uses by default. A streamed, aborted or otherwise different form of a call is its own scenario.
- The bug-class registry, `suite/bug-classes.json`, with seven classes.
- `wiretruth serve <fixture>` replays one fixture on 127.0.0.1 for manual reproduction, until Ctrl-C. The replay
  server sends stream events, NDJSON lines and raw chunks one HTTP chunk each, can drop the connection before the
  final chunk, and logs every request without credentials, noting whether each response was sent in full.
- Lint rejects an `abort` ending on a `json` or `text` body, and an empty `chunks_b64` chunk.
- `wiretruth record` records `openai-chat` responses into fixtures over plain HTTP, with no SDK in between. It
  keeps only the `content-type` and `retry-after` headers, stores the request, the models and a hash of the raw
  body, and computes the truth right away. A new recording becomes the fixture the cell uses; the one it replaces
  is kept as a dated variant. `--dry-run` prints the exact request with the key masked. A manually started
  `record` workflow records in CI and pushes a `record/*` branch.
- `wiretruth lint` recomputes each `openai-chat` fixture's truth from its exchanges, and scans every file under
  `suite/` and `results/` for keys, tokens, organization and project ids, and credential headers, including those
  behind JSON escapes or in the JSON of a stream event, also one split over several `data:` lines. The recorder runs
  the same scan on the raw body before it parses it, and on the fixture before it writes. Neither prints a flagged
  value in any other message.
- The first scenario, `truncation.text`: plain text cut off by the output token limit.
- Two more truncation scenarios: `truncation.text-stream`, the same text streamed, and
  `truncation.structured-output`, a JSON object for a strict schema cut off halfway.
- Each truncation scenario has a SHOULD requirement that the partial text is reported exactly as the provider sent
  it.
- The first recorded fixtures: the three truncation scenarios on `openai-chat`, recorded in CI against
  `gpt-6-luna`.

### Results
- any-llm 1.33.0, the first library results: PASS on all three truncation scenarios on `openai-chat`
  ([results/any-llm/1.33.0.json](results/any-llm/1.33.0.json)).

[Unreleased]: https://github.com/kartsan03/wiretruth/compare/v0.7.0...HEAD
[0.7.0]: https://github.com/kartsan03/wiretruth/compare/v0.6.0...v0.7.0
[0.6.0]: https://github.com/kartsan03/wiretruth/compare/v0.5.0...v0.6.0
[0.5.0]: https://github.com/kartsan03/wiretruth/compare/v0.4.0...v0.5.0
[0.4.0]: https://github.com/kartsan03/wiretruth/compare/v0.3.0...v0.4.0
[0.3.0]: https://github.com/kartsan03/wiretruth/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/kartsan03/wiretruth/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/kartsan03/wiretruth/releases/tag/v0.1.0
