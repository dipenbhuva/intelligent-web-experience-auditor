# Observability

Everything is set up in `src/web_auditor/observability.py`. Tracing and metrics go through Logfire
(which is OpenTelemetry underneath); logs use Python's standard `logging` module and are sent to
Logfire and to a local file.

## Where to look

| You want | Where |
|---|---|
| The dashboard: live view, traces, log search, metrics, SQL, eval experiments | your Logfire project. The server prints its link as the first line on startup. |
| One audit end to end | in Logfire, filter on `audit_id` (the id is in the page URL after `?audit=`) |
| Logs without any account | `logs/auditor.jsonl`, for example `grep <audit_id> logs/auditor.jsonl` |
| Spans as they happen | the terminal running the server (`AUDITOR_CONSOLE_TRACES=false` turns that off) |
| Cost and reliability of one audit, no tools | the "Run details" panel of the report |

### Turning the dashboard on

1. Create a project at <https://logfire.pydantic.dev>.
2. Project → Settings → Write tokens → create one.
3. Put it in `.env` as `LOGFIRE_TOKEN` and restart.

Without a token nothing leaves the machine. The token is read by the app's own settings and passed
to Logfire, because Logfire itself does not read `.env` files.

## Traces

One trace per audit:

```
audit https://example.com                      audit_id, url, max_pages
├─ stage crawl                                 GET robots.txt, GET each page
├─ stage pagespeed                             GET www.googleapis.com/…/runPagespeed
├─ stage profile
│  └─ agent business-profiler
│     └─ business-profiler run
│        └─ chat anthropic/claude-sonnet-5.5   model, tokens, full prompt and response
│           └─ POST openrouter.ai/…/chat/completions
├─ stage inspect
├─ stage seo            └─ agent seo-specialist → run → chat → POST
├─ stage accessibility  └─ agent accessibility-specialist → …
├─ stage performance    └─ agent performance-specialist → …
├─ stage content        └─ agent content-specialist → …
└─ stage synthesize     └─ agent synthesizer → run → chat anthropic/claude-opus-5.5 → POST
```

- Nine `stage` spans and six `agent` spans per audit. The four specialist stages overlap in time.
- The `chat` and HTTP spans come from `logfire.instrument_pydantic_ai()` and `logfire.instrument_httpx()`; the `audit`, `stage` and `agent` spans are the app's own.
- When a grounding check sends an answer back, the rejection and the model's second attempt appear as separate steps under that agent.
- `audit_id` is set as baggage, so it is an attribute on every span beneath the audit, not only on the root.
- The audit runs in a fresh context, so it is the root of its own trace rather than a 60-second child of the 2-millisecond request that started it.
- Each HTTP request to the app is also a span, from the OpenTelemetry ASGI middleware. (`logfire.instrument_fastapi()` is not used: version 6.2 crashes on startup with FastAPI 0.168.)
- A `robots.txt` that answers 404 is marked as expected, so a site without one does not show up as an error. Every other 4xx or 5xx is still an error.

## Logs

Standard `logging`, two destinations: Logfire, and `logs/auditor.jsonl` (one JSON object per line,
rotating at 5 MB, three backups).

Every record carries the current `audit_id`, added by a logging filter from a context variable.

| Message | Level | Fields |
|---|---|---|
| `audit started` | info | url, max_pages, goal_stated |
| `stage finished` | info | stage, duration_ms, detail |
| `business profiled` | info | business_type, goal, source |
| `specialist finished` | info | agent, findings, duration_ms, tokens, grounding_retries |
| `ungrounded output rejected` | warning | agent, the problems found |
| `pagespeed unavailable: …` | warning | the reason |
| `audit rejected: …` | warning | the user-facing reason (robots.txt, private address, HTTP error) |
| `specialist failed`, `business profiler failed`, `synthesizer failed` | error | traceback |
| `audit crashed` | error | traceback; the user sees a generic message |
| `audit finished` | info | findings, duration_ms |

Expected failures are warnings with a message that is safe to show the user. Unexpected ones keep
their detail in the log and out of the UI. The JSON formatter never raises: a value it cannot
serialise is converted to a string.

## Metrics

| Metric | Type | Attributes | Answers |
|---|---|---|---|
| `auditor.audits` | counter | outcome (done, rejected, failed) | how many audits, and how they ended |
| `auditor.audit.duration` | histogram, ms | outcome | how long an audit takes |
| `auditor.stage.duration` | histogram, ms | stage | where the time goes |
| `auditor.findings` | counter | dimension, severity | what kind of findings are produced |
| `auditor.llm.tokens` | counter | agent, direction | what each agent costs |
| `auditor.grounding.rejections` | counter | agent | how often a model's answer was sent back |

`auditor.grounding.rejections` is the closest thing to a live "is the AI behaving" signal: a rise
means a model has started citing evidence that does not exist.

## Evals in Logfire

Under "AI Evaluations" the dataset `pane-audit-quality` lists each run of the regression eval suite
as an experiment, with per-case scores and assertions and the agent traces underneath. The four
headline evals are recorded as spans named `eval <name>`; they do not appear in the experiments
view.

## Secrets

- The PageSpeed key travels in a request header, so it is not in the traced URL.
- A check in the Logfire UI found no API key or Authorization value in the PageSpeed or model request spans.
- Model request spans contain the full prompt, which includes text from the audited pages.

## Known noise

- Model request spans are large (14 to 31 KB each) because they hold the full prompt.
- Pydantic AI emits a `pydantic_ai.cache.not_enabled` event on each model call.
