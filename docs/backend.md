# Backend

Python 3.12, FastAPI on Uvicorn. Everything is in `src/web_auditor/`.

## HTTP API (`api.py`)

| Method and path | Purpose | Notes |
|---|---|---|
| `POST /api/audits` | start an audit | body `{url, max_pages?, goal?}`; returns `202 {id, url}`; `422` for an invalid URL, more than 5 pages, or a goal over 300 characters |
| `GET /api/audits/{id}` | job status and, when finished, the full report | `404` for an unknown id |
| `GET /api/audits/{id}/events` | live progress as server-sent events | `progress` events, then one `done` or `failed`; replays from the start for late joiners |
| `GET /api/audits/{id}/report.md` | the report as Markdown | `409` if there is no report yet |
| `GET /api/audits/{id}/report.pdf` | the report as a PDF download | generated in a worker thread |
| `GET /api/audits` | the eight most recent finished audits | read from disk |
| `GET /healthz` | liveness | |
| `GET /`, `/static/*` | the UI | |
| `GET /docs` | FastAPI's generated API reference | |

## Jobs and storage (`service.py`)

- `AuditService.start()` creates an `AuditJob`, starts the graph as an `asyncio` task and returns at once. The task runs in a fresh context, so the audit is its own trace.
- Progress events are appended to the job and listeners are woken through an `asyncio.Condition`, so an event cannot be missed between a check and a wait.
- At most 50 jobs are kept in memory; the oldest finished ones are evicted first.
- A finished report is written to `data/reports/{id}.json`. Ids are 12 hexadecimal characters and are validated before they touch the filesystem, so an id from the URL cannot escape that folder.
- Expected failures (`AuditError`: robots.txt, private address, HTTP error, not HTML) become the job's error message. Anything unexpected is logged with its traceback and the user sees a generic message.

## Fetching (`fetcher.py`)

Rules enforced on every request:

| Rule | Detail |
|---|---|
| Scheme | `http` and `https` only; `example.com` is accepted and becomes `https://example.com`; URLs with credentials are refused |
| Private addresses | the host is resolved before every request, including redirect targets; any non-public address is refused (`AUDITOR_ALLOW_PRIVATE_HOSTS=true` turns this off for local testing) |
| robots.txt | fetched first and obeyed for the tool's user agent; `401`/`403` means keep out; `404` means no rules |
| Size | at most 2 MB of HTML per page, read as a stream; larger pages are truncated and the report says so |
| Time | 15-second timeout, at most 5 redirects |
| Pages | at most 5 per audit; one request each, plus `robots.txt` |
| Identity | user agent `PaneAuditor/0.1 (website audit tool; respects robots.txt)` |

Further pages are the first same-site links in document order (navigation tends to come first),
de-duplicated, skipping files such as PDFs and images, and skipping anything robots.txt disallows.

Known gaps: the address check resolves DNS separately from the connection, so DNS rebinding is not
covered; `robots.txt` is read without a size cap; `Crawl-delay` is not honoured.

## Extraction (`extractor.py`)

`extract_facts()` turns one page's HTML into a `PageFacts` object. It walks the document once and
hands each tag to a method named after it, so cost is linear in the number of elements. It records:
language, title, meta description, canonical, robots meta, viewport, Open Graph tags, JSON-LD
types, headings, images, links, scripts, stylesheets, form fields and their labels, links and
buttons without an accessible name, and the visible text.

No JavaScript is run. This is the HTML the server sent, not the rendered page.

## The 26 checks (`checks.py`)

Each check is a small function returning pass, warn, fail or info with a summary and, where useful,
an excerpt of the page. Thresholds are constants in the code.

**Search visibility**

| Check | Weight | Pass | Warn | Fail |
|---|---|---|---|---|
| `title` | 3 | 15 to 60 characters | outside that range | missing |
| `meta-description` | 2 | 70 to 160 characters | outside that range | missing |
| `h1` | 2 | exactly one | more than one | none |
| `canonical` | 1 | declared | missing | |
| `indexable` | 3 | no `noindex` | | `noindex` in meta robots or `X-Robots-Tag` |
| `open-graph` | 1 | title, description and image | some missing | all missing |
| `structured-data` | 1 | JSON-LD present | none | |

**Accessibility**

| Check | Weight | Pass | Warn | Fail |
|---|---|---|---|---|
| `lang` | 2 | `<html lang>` set | | missing |
| `image-alt` | 3 | every image has an `alt` attribute (empty is allowed) | | any without |
| `form-labels` | 3 | every field has a programmatic label | | any without |
| `control-names` | 3 | every link and button has an accessible name | | any without |
| `heading-order` | 1 | levels descend without skipping | a level is skipped | |
| `zoom` | 2 | viewport set, zoom allowed | | no viewport, `user-scalable=no`, or `maximum-scale` below 2 |
| `link-text` | 1 | no generic link text | "click here", "read more" and similar | |

**Performance** (one request from the audit machine; not lab or field data)

| Check | Weight | Pass | Warn | Fail |
|---|---|---|---|---|
| `response-time` | 3 | 800 ms or less | up to 1,800 ms | slower |
| `html-size` | 1 | 100 KB or less | up to 500 KB | larger |
| `compression` | 2 | `Content-Encoding` present, or the page fits in one packet | | uncompressed |
| `caching` | 1 | `Cache-Control` set | not set | |
| `blocking-scripts` | 3 | no synchronous external scripts in `<head>` | one or two | three or more |
| `third-party-scripts` | 2 | five or fewer from other hosts | up to twelve | more |
| `image-dimensions` | 2 | all images declare width and height | up to half do not | more than half do not |
| `lazy-images` | 1 | images after the first three use `loading="lazy"` | up to half do not | more than half do not |

**Content** (weight 0: recorded and citable, never scored)

| Check | What it records |
|---|---|
| `word-count` | visible words; warns under 150 and notes the page may be rendered by JavaScript |
| `outline` | the heading outline |
| `calls-to-action` | link labels that read as calls to action |
| `page-text` | up to 6,000 characters of visible text in source order: exactly what the content agent reads |

Some checks do not apply to every page (no images, no forms) and are skipped there.

### Scoring

`score_dimensions()`: for each dimension, pass earns the check's full weight, warn half, fail
nothing; the score is earned weight over possible weight, as a percentage. Info items and
zero-weight items (content, PageSpeed) are neither scored nor counted. Content therefore has no
score by design: a pass rate over three counting rules would be a number without meaning.

Each score is shown with two companions added in `pipeline.py`: Google's Lighthouse score for the
same area (first page only) and the count and worst severity of findings in that dimension.

## Exports

- **Markdown** (`report_md.py`): summary, business context, scores, priorities, every finding with its evidence, limitations.
- **PDF** (`report_pdf.py`): the whole report including all observations and run details, laid out for print with fpdf2. DejaVu fonts are bundled because page text can be any language; characters they lack (emoji, CJK, Arabic) print as `?`. Evidence excerpts are cut at 420 characters; the JSON has them in full.
- **JSON**: `GET /api/audits/{id}` is the complete report.

## Configuration (`config.py`)

Read from the environment or a `.env` file by `pydantic-settings`. See `.env.example`.

| Variable | Default | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` | none | route to the models; with it, model names are OpenRouter slugs |
| `AUDITOR_SPECIALIST_MODEL` | `anthropic/claude-sonnet-5.5` | profiler and the four specialists |
| `AUDITOR_SYNTHESIS_MODEL` | `anthropic/claude-opus-5.5` | the lead |
| `AUDITOR_JUDGE_MODEL` | `openai/gpt-6.3-astra` | grader used only by the evals |
| `AUDITOR_AGENT_RETRIES` | 2 | corrections allowed after a rejected answer |
| `AUDITOR_AGENT_TIMEOUT_S` | 120 | per agent |
| `PAGESPEED_API_KEY` | none | Google PageSpeed Insights key |
| `AUDITOR_PAGESPEED` | true | turn PageSpeed off |
| `AUDITOR_PAGESPEED_TIMEOUT_S` | 90 | |
| `AUDITOR_MAX_PAGES` | 3 | default pages per audit (the form can ask for up to 5) |
| `AUDITOR_FETCH_TIMEOUT_S` | 15 | |
| `AUDITOR_MAX_HTML_BYTES` | 2000000 | |
| `AUDITOR_ALLOW_PRIVATE_HOSTS` | false | allow localhost and private networks |
| `LOGFIRE_TOKEN` | none | send traces, logs and metrics to Logfire |
| `AUDITOR_CONSOLE_TRACES` | true | print spans to the terminal |
| `AUDITOR_LOG_LEVEL`, `AUDITOR_LOG_DIR` | `INFO`, `logs` | |
| `AUDITOR_REPORT_DIR` | `data/reports` | where finished reports are stored |
| `AUDITOR_HOST`, `AUDITOR_PORT` | `127.0.0.1`, `8000` | where the server listens |

Without an OpenRouter key, set the two model variables to Pydantic AI names such as
`anthropic:claude-sonnet-5-5` and provide that provider's own key (`ANTHROPIC_API_KEY`).

## What the backend does not have

No database, no authentication, no rate limiting, no cap on concurrent audits, no time budget on
HTML parsing. It is built to run locally for one person.
