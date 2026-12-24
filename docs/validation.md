# Validation against fixed bugs

These bugs reproduce in committed results before an upstream fix and improve after it. The fixes provide
independent confirmation of the findings: library maintainers agreed there was a problem and changed the
library. Each grade below comes from the linked results files; the versions are the tested releases, which can
be later than the first release containing the fix. The site's
[Fixed upstream](https://kartsan03.github.io/wiretruth/fixed.html) page is generated from the same files and lists
every fix they verify, which can include fixes not described here yet.

| Bug and fix | Found by | Scenario and providers | Before → grade | After → grade | Results files |
|---|---|---|---|---|---|
| any-llm [#1471](https://github.com/mozilla-ai/any-llm/issues/1471): unfamiliar finish values rejected; fixed by [#1504](https://github.com/mozilla-ai/any-llm/pull/1504) | wiretruth | `finish.unknown-value`: `openai-chat`, `ollama-openai` | 1.33.0 → WRONG | 1.38.0 → PASS | [before](../results/any-llm/1.33.0.json), [after](../results/any-llm/1.38.0.json) |
| any-llm [#1472](https://github.com/mozilla-ai/any-llm/issues/1472): tool-call ids replaced; fixed by [#1514](https://github.com/mozilla-ai/any-llm/pull/1514) | wiretruth | `tools.parallel-calls`, `tools.parallel-calls-stream`: `gemini` | 1.33.0 → WRONG | 1.38.0 → PASS | [before](../results/any-llm/1.33.0.json), [after](../results/any-llm/1.38.0.json) |
| Vercel AI SDK [#23450](https://github.com/vercel/ai/issues/23450): in-stream error ignored; fixed by [#23459](https://github.com/vercel/ai/pull/23459) in `@ai-sdk/google` 4.0.99 | wiretruth | `stream.error-midstream`: `gemini` | `ai` 7.0.142 (Google 4.0.98) → WRONG | `ai` 7.0.146 (Google 4.0.101) → PASS | [before](../results/vercel-ai/7.0.142.json), [after](../results/vercel-ai/7.0.146.json) |
| Vercel AI SDK [#23449](https://github.com/vercel/ai/issues/23449): incomplete stream reported as finished; fixed by [#23814](https://github.com/vercel/ai/pull/23814) | wiretruth | `stream.missing-finish`: `openai-chat`, `openai-responses`, `anthropic`, `gemini` | `ai` 7.0.146 → WRONG | `ai` 7.0.153 → PASS | [before](../results/vercel-ai/7.0.146.json), [after](../results/vercel-ai/7.0.153.json) |
| TanStack AI [#1853](https://github.com/TanStack/ai/issues/1853): truncated tool call loses the length finish and triggers retries; fixed by [#1874](https://github.com/TanStack/ai/pull/1874) | wiretruth | `truncation.tool-call-args-stream`: `openai-chat` | 0.71.0 → WRONG | 1.0.0 → PASS | [before](../results/tanstack-ai/0.71.0.json), [after](../results/tanstack-ai/1.0.0.json) |
| TanStack AI [#1852](https://github.com/TanStack/ai/issues/1852): native Ollama stream cut by the token limit finishes as `stop`; fixed by [#2077](https://github.com/TanStack/ai/pull/2077) in `@tanstack/ai-ollama` 1.1.1 | wiretruth | `truncation.text-stream`: `ollama` | 1.0.0 → WRONG | 1.4.0 → PASS | [before](../results/tanstack-ai/1.0.0.json), [after](../results/tanstack-ai/1.4.0.json) |
| LiteLLM [#46542](https://github.com/BerriAI/litellm/issues/46542): a stream that ends without a finish reason is reported as `stop`; fixed by [#47665](https://github.com/BerriAI/litellm/pull/47665) in 1.109.0 and, for `gemini`, by [#53187](https://github.com/BerriAI/litellm/pull/53187) in 1.112.0. Neither PR links the issue; the maintainer named both when closing it | wiretruth | `stream.missing-finish`: `anthropic`, `gemini`, `ollama`, `ollama-openai`, `openai-chat` | 1.105.5 → WRONG | 1.109.0 → PASS (`gemini`: 1.112.2 → PASS) | [before](../results/litellm/1.105.5.json), [after](../results/litellm/1.109.0.json), [`gemini` after](../results/litellm/1.112.2.json) |
| TanStack AI [#2130](https://github.com/TanStack/ai/issues/2130): Gemini stream without a finish reason has no terminal event; fixed by [#2124](https://github.com/TanStack/ai/pull/2124) in `@tanstack/ai-gemini` 1.2.3, which doesn't link the issue | wiretruth | `stream.missing-finish`: `gemini` | 1.4.0 → LOSSY | 1.8.0 → PASS | [before](../results/tanstack-ai/1.4.0.json), [after](../results/tanstack-ai/1.8.0.json) |
| pydantic-ai [#7816](https://github.com/pydantic/pydantic-ai/issues/7816): unfamiliar finish values rejected; fixed by [#11119](https://github.com/pydantic/pydantic-ai/pull/11119) | reported by others, confirmed by wiretruth | `finish.unknown-value`: `openai-chat`, `ollama-openai` | 2.56.0 → WRONG | 2.61.0 → LOSSY | [before](../results/pydantic-ai/2.56.0.json), [after](../results/pydantic-ai/2.61.0.json) |
| pydantic-ai [#12399](https://github.com/pydantic/pydantic-ai/issues/12399): truncated structured output fails after retries with a generic error; fixed by [#12407](https://github.com/pydantic/pydantic-ai/pull/12407) | reported by others, confirmed by wiretruth | `truncation.structured-output`: `anthropic`, `gemini`, `ollama-openai`, `openai-chat`, `openai-responses` | 2.61.0 → LOSSY | 2.68.0 → PASS | [before](../results/pydantic-ai/2.61.0.json), [after](../results/pydantic-ai/2.68.0.json) |
| pydantic-ai on Ollama [#7125](https://github.com/ollama/ollama/issues/7125): Ollama's OpenAI-compatible endpoint ignored `max_completion_tokens` before v0.40.23, the only limit field `OllamaModel` sent; fixed in pydantic-ai by [#12552](https://github.com/pydantic/pydantic-ai/pull/12552) in 2.69.0, which sends `max_tokens` | reported by others, confirmed by wiretruth | `request.max-tokens-ollama-openai`: `ollama-openai` | 2.68.0 → WRONG | 2.71.0 → PASS | [before](../results/pydantic-ai/2.68.0.json), [after](../results/pydantic-ai/2.71.0.json) |
| any-llm [#1637](https://github.com/mozilla-ai/any-llm/issues/1637): a stream that ends before its terminal signal returns normally; fixed by [#1661](https://github.com/mozilla-ai/any-llm/pull/1661) (Ollama) and [#1666](https://github.com/mozilla-ai/any-llm/pull/1666) (OpenAI Chat) in 1.54.0, and [#1673](https://github.com/mozilla-ai/any-llm/pull/1673) (Gemini) and [#1675](https://github.com/mozilla-ai/any-llm/pull/1675) (Anthropic) in 1.55.0 | wiretruth | `stream.missing-finish`: `anthropic`, `gemini`, `ollama`, `ollama-openai`, `openai-chat` | 1.53.1 → LOSSY | 1.55.0 → PASS | [before](../results/any-llm/1.53.1.json), [after](../results/any-llm/1.55.0.json) |
| pydantic-ai [#10382](https://github.com/pydantic/pydantic-ai/issues/10382): a stream that ends before the provider's terminal event is reported as complete; fixed by [#14086](https://github.com/pydantic/pydantic-ai/pull/14086) in 2.77.0 | wiretruth | `stream.missing-finish`: `anthropic`, `gemini`, `openai-responses` | 2.71.0 → WRONG | 2.77.0 → PASS | [before](../results/pydantic-ai/2.71.0.json), [after](../results/pydantic-ai/2.77.0.json) |
| pydantic-ai [#14120](https://github.com/pydantic/pydantic-ai/issues/14120): an external (deferred) tool call cut off by the token limit ends in a retry error, not `IncompleteToolCall`; fixed by [#14125](https://github.com/pydantic/pydantic-ai/pull/14125) in 2.73.0 | wiretruth | `truncation.tool-call-args`: `openai-chat`, `openai-responses`; `truncation.tool-call-args-stream`: `anthropic`, `openai-chat`, `openai-responses` | 2.71.0 → LOSSY | 2.77.0 → PASS | [before](../results/pydantic-ai/2.71.0.json), [after](../results/pydantic-ai/2.77.0.json) |

pydantic-ai keeps the response and the original value in `provider_details`, but exposes no finish reason.
That is LOSSY, not PASS. wiretruth's later report was closed as a duplicate of #7816.

## Reproduction fixtures

Models below are each fixture's `provenance.returned_model`; dates are from `provenance.recorded_at` for
recordings. Constructed fixtures are labelled `derived` or `documented` instead of being given a recording date.
Replaying fixtures recorded on today's models is fine: the wire shape is what matters, not the model name.

- **any-llm #1471 and pydantic-ai #7816:** `openai-chat`
  [finish.unknown-value](../suite/fixtures/openai-chat/finish.unknown-value.json) (`gpt-6-luna`, derived), and
  `ollama-openai` [finish.unknown-value](../suite/fixtures/ollama-openai/finish.unknown-value.json)
  (`qwen3.5:0.8b`, derived).
- **any-llm #1472:** `gemini` [tools.parallel-calls](../suite/fixtures/gemini/tools.parallel-calls.json) and
  [tools.parallel-calls-stream](../suite/fixtures/gemini/tools.parallel-calls-stream.json)
  (both `gemini-3.5-flash-lite`, recorded 2026-10-13).
- **Vercel #23450:** `gemini` [stream.error-midstream](../suite/fixtures/gemini/stream.error-midstream.json)
  (`gemini-3.5-flash-lite`, derived). The error frame is injected into a recording; no live mid-stream Gemini
  error has been observed.
- **Vercel #23449:** [stream.missing-finish](../suite/fixtures/openai-chat/stream.missing-finish.json) over
  `openai-chat` (`gpt-6-luna`, derived), [openai-responses](../suite/fixtures/openai-responses/stream.missing-finish.json)
  (`gpt-6-luna`, derived), [anthropic](../suite/fixtures/anthropic/stream.missing-finish.json)
  (`claude-sonnet-5-5`, derived from documented), and
  [gemini](../suite/fixtures/gemini/stream.missing-finish.json) (`gemini-3.5-flash-lite`, derived).
- **TanStack #1853:** `openai-chat`
  [truncation.tool-call-args-stream](../suite/fixtures/openai-chat/truncation.tool-call-args-stream.json)
  (`gpt-6-luna`, recorded 2026-10-11). This is the only cell whose grade changed between these TanStack results.
- **TanStack #1852:** `ollama` [truncation.text-stream](../suite/fixtures/ollama/truncation.text-stream.json)
  (`qwen3.5:0.8b`, recorded 2026-10-12).
- **TanStack #2130:** `gemini` [stream.missing-finish](../suite/fixtures/gemini/stream.missing-finish.json)
  (`gemini-3.5-flash-lite`, derived).
- **LiteLLM #46542:** [stream.missing-finish](../suite/fixtures/openai-chat/stream.missing-finish.json) over
  `openai-chat` (`gpt-6-luna`, derived), [anthropic](../suite/fixtures/anthropic/stream.missing-finish.json)
  (`claude-sonnet-5-5`, derived from documented), [gemini](../suite/fixtures/gemini/stream.missing-finish.json)
  (`gemini-3.5-flash-lite`, derived), and [ollama](../suite/fixtures/ollama/stream.missing-finish.json) and
  [ollama-openai](../suite/fixtures/ollama-openai/stream.missing-finish.json) (both `qwen3.5:0.8b`, derived). The
  `gemini` cell stayed WRONG through 1.111.1. The weekly run went from 1.111.1 to 1.112.2, so 1.112.0 itself was not
  tested.
- **pydantic-ai #12399:** [truncation.structured-output](../suite/fixtures/openai-chat/truncation.structured-output.json)
  over `openai-chat` (`gpt-6-luna`, recorded 2026-11-10),
  [openai-responses](../suite/fixtures/openai-responses/truncation.structured-output.json) (`gpt-6-luna`, recorded
  2026-10-11), [ollama-openai](../suite/fixtures/ollama-openai/truncation.structured-output.json) (`qwen3.5:0.8b`,
  recorded 2026-10-12), [gemini](../suite/fixtures/gemini/truncation.structured-output.json)
  (`gemini-3.5-flash-lite`, recorded 2026-10-13) and [anthropic](../suite/fixtures/anthropic/truncation.structured-output.json)
  (`claude-sonnet-5-5`, documented). The forced-tool cell stays LOSSY in 2.83.0; the tool-call truncation cells
  are the #14120 row.
- **pydantic-ai on Ollama #7125:** `ollama-openai`
  [request.max-tokens-ollama-openai](../suite/fixtures/ollama-openai/request.max-tokens-ollama-openai.json)
  (`qwen3.5:0.8b`, recorded 2026-10-12). The check reads the request, so the cell passes on the field pydantic-ai
  sends. Ollama itself applies `max_completion_tokens` since v0.40.23
  ([#20513](https://github.com/ollama/ollama/pull/20513)), and the scenario has accepted either field since 2026-12-21.
  The 2.68.0 WRONG comes from the earlier scenario, which accepted only `max_tokens`. The current one accepts the
  field 2.68.0 sent.
- **any-llm #1637:** [stream.missing-finish](../suite/fixtures/openai-chat/stream.missing-finish.json) over
  `openai-chat` (`gpt-6-luna`, derived), [anthropic](../suite/fixtures/anthropic/stream.missing-finish.json)
  (`claude-sonnet-5-5`, derived from documented), [gemini](../suite/fixtures/gemini/stream.missing-finish.json)
  (`gemini-3.5-flash-lite`, derived), and [ollama](../suite/fixtures/ollama/stream.missing-finish.json) and
  [ollama-openai](../suite/fixtures/ollama-openai/stream.missing-finish.json) (both `qwen3.5:0.8b`, derived). The
  issue was closed as completed on 2026-12-15.
- **pydantic-ai #10382:** [stream.missing-finish](../suite/fixtures/anthropic/stream.missing-finish.json) over
  `anthropic` (`claude-sonnet-5-5`, derived from documented), [gemini](../suite/fixtures/gemini/stream.missing-finish.json)
  (`gemini-3.5-flash-lite`, derived) and [openai-responses](../suite/fixtures/openai-responses/stream.missing-finish.json)
  (`gpt-6-luna`, derived). The `openai-chat` and `ollama-openai` cells stay WRONG: pydantic-ai keeps the Chat
  Completions clean-EOF `stop` on purpose ([#6610](https://github.com/pydantic/pydantic-ai/issues/6610), opt-in
  strict detection in [#7096](https://github.com/pydantic/pydantic-ai/pull/7096)).
- **pydantic-ai #14120:** [truncation.tool-call-args](../suite/fixtures/openai-chat/truncation.tool-call-args.json)
  over `openai-chat` and [openai-responses](../suite/fixtures/openai-responses/truncation.tool-call-args.json), and
  [truncation.tool-call-args-stream](../suite/fixtures/openai-chat/truncation.tool-call-args-stream.json) over
  `openai-chat` and [openai-responses](../suite/fixtures/openai-responses/truncation.tool-call-args-stream.json) (all
  `gpt-6-luna`, recorded 2026-10-11), and [anthropic](../suite/fixtures/anthropic/truncation.tool-call-args-stream.json)
  (`claude-sonnet-5-5`, documented). The weekly run went from 2.71.0 to 2.77.0, so 2.73.0 itself was not tested.

The other consecutive result comparisons add no fixed-bug rows: LiteLLM 1.105.1 → 1.105.5 and any-llm
1.38.0 → 1.40.2 have unchanged grades. The Vercel comparisons change only the cells listed above.
TanStack 1.0.0 → 1.4.0 also moves `stream.missing-finish` over `anthropic` LOSSY → PASS
([#2042](https://github.com/TanStack/ai/pull/2042), `@tanstack/ai-anthropic` 1.1.1); wiretruth graded that gap but
filed no issue for it, so it has no row above. TanStack 1.4.0 → 1.8.0 also moves `stream.error-midstream` over
`gemini` WRONG → LOSSY: `@google/genai` 2.30.0 still drops the error event
([googleapis/js-genai#2087](https://github.com/googleapis/js-genai/issues/2087), open), and #2124 reports the
stream that ends after it as TanStack's own error, not Google's. The upstream bug isn't fixed, so it has no row
above.

## Not checked yet

- LiteLLM's older Gemini empty-candidate bug (`truncation.reasoning-only`): no committed results for a release
  before the fix.
- any-llm [#1389](https://github.com/mozilla-ai/any-llm/pull/1389) (`request.no-injected-options`): no committed
  results for a release before the fix.
- TanStack [#1548](https://github.com/TanStack/ai/pull/1548) (`truncation.structured-output` over `ollama`): no
  committed results for the older adapter versions on either side of the fix.
- TanStack [#1426](https://github.com/TanStack/ai/issues/1426)/[#1427](https://github.com/TanStack/ai/pull/1427):
  not runnable with the current shim; `chat({ outputSchema })` always streams, so the non-streamed fixture is
  UNSUPPORTED.
