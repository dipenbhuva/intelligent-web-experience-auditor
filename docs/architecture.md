# Architecture

## Stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12, managed with `uv` | one tool installs Python and dependencies |
| Web server | FastAPI on Uvicorn | async, typed request and response models, server-sent events |
| Orchestration | LangGraph `StateGraph` | declares order, fan-out and fan-in; streams progress |
| Agents | Pydantic AI | typed output, output validators, retries, test models |
| Models | Claude Sonnet 5.5 (profiler and specialists), Claude Opus 5.5 (lead), through OpenRouter | narrow parallel work on the cheaper model, one cross-cutting ranking call on the stronger one |
| Data shapes | Pydantic v2 everywhere | one schema for LLM output, API, storage and exports |
| HTTP client and HTML | httpx, BeautifulSoup with lxml | fast, deterministic, nothing to install |
| Rendered-page data | Google PageSpeed Insights API | Lighthouse and real-user data without running a browser |
| Frontend | one static HTML page, plain CSS and JavaScript | no build step; one command runs everything |
| PDF | fpdf2 with bundled DejaVu fonts | pure Python, no browser or system library |
| Observability | Logfire (OpenTelemetry) plus the standard `logging` module | traces, logs and metrics in one place; works offline |
| Tests and evals | pytest, pydantic-evals | stub models for tests; real models for evals |
| Storage | in-memory jobs, JSON files on disk | no database to set up |

## The pipeline

One audit is one run of a LangGraph graph (`src/web_auditor/pipeline.py`).

```
                     ┌─▶ pagespeed ──┐
                     │  (Lighthouse) │
 URL ──▶  crawl  ────┤               ├─▶ inspect ──▶ ┌─ seo ───────────┐ ──▶ synthesize ──▶ report
(+ goal) robots.txt, │               │   26 checks   ├─ accessibility ─┤     rank against
         ≤ 5 pages   └─▶ profile ────┘   + scores    ├─ performance ───┤     the goal,
                        (what is the                 └─ content ───────┘     summarise
                         site for?)
   code                code / AI           code            AI (parallel)          AI
```

| Stage | Kind | What it does | Output added to the graph state |
|---|---|---|---|
| `crawl` | code | normalises the URL, reads `robots.txt`, fetches the first page, picks up to four more same-site pages, parses each into facts | `pages` |
| `pagespeed` | code | one call to Google PageSpeed Insights for the first page | `pagespeed`, `pagespeed_evidence` |
| `profile` | AI | states what the business is, who it serves and the site's main goal | `business` |
| `inspect` | code | runs the 26 checks on every page, merges PageSpeed evidence, computes scores, builds the grounding context | `evidence`, `scores`, `grounding` |
| `seo`, `accessibility`, `performance`, `content` | AI, in parallel | each turns its own dimension's evidence into findings | `specialist_results` |
| `synthesize` | AI | numbers the findings, ranks them, writes the summary, assembles the report | `report` |

Ordering rules worth knowing:

- `pagespeed` and `profile` start only after `crawl` succeeds, so nothing is sent to Google or to a
  model for a URL that `robots.txt` refused or that points at a private address.
- They then run side by side, so the profiler's few seconds are hidden inside the 10 to 40 seconds
  PageSpeed takes.
- The four specialists run in the same step; the audit takes about as long as the slowest one.
- A typical three-page audit takes 40 to 60 seconds and 60k to 70k tokens.

Every stage is wrapped by one decorator (`stage` in `pipeline.py`) that opens a trace span, records
a duration metric, writes a log line and emits the "started" and "finished" events the UI draws.

## Data flow

```
PageSnapshot ──extract──▶ PageFacts ──checks──▶ Evidence ──┐
(raw HTML, headers)      (titles, images,     (one fact,   │
                          links, text …)       stable id)  ├─▶ agents ──▶ FindingDraft ──verify──▶ Finding
PageSpeed JSON ─────────────parse────────────▶ Evidence ───┘                                         │
                                                                                                     ▼
                                                    BusinessProfile ──▶ Synthesis ──▶ AuditReport
```

All of these are Pydantic models in `src/web_auditor/models.py`, in three groups:

- **Observed** (made by code): `PageSnapshot`, `PageFacts`, `Evidence`, `PageSpeedSummary`.
- **AI output** (validated before use): `BusinessProfileOutput`, `FindingDraft`, `SpecialistOutput`, `SynthesisOutput`.
- **Report** (what the app returns): `Finding`, `Synthesis`, `DimensionScore`, `AgentTelemetry`, `AuditReport`.

An evidence id says where a fact came from:

| Id | Meaning |
|---|---|
| `p1.seo.title` | page 1, SEO, the title check (read from the server's HTML) |
| `p2.a11y.image-alt` | page 2, accessibility, image alt text |
| `p1.content.page-text` | page 1, the visible text the content agent reads |
| `psi.perf.lcp` | Google PageSpeed, performance, Largest Contentful Paint (first page only) |

## Request lifecycle

1. The browser posts `{url, max_pages, goal}` to `POST /api/audits`. The URL is validated; the response is `202` with an audit id.
2. `AuditService` starts the graph as a background task in its own trace context.
3. The browser opens `GET /api/audits/{id}/events`, a server-sent-events stream. Each stage start and finish arrives as a `progress` event; the stream ends with `done` or `failed`.
4. On `done` the browser fetches `GET /api/audits/{id}` once and renders the report.
5. The report is also written to `data/reports/{id}.json`, so it survives a restart and can be reopened by URL.

## Code map

```
src/web_auditor/
  config.py         settings from environment / .env
  models.py         every data shape
  fetcher.py        robots.txt, private-address guard, bounded fetch, page selection
  extractor.py      HTML -> PageFacts, one pass over the DOM
  checks.py         PageFacts -> Evidence; scoring
  pagespeed.py      Google PageSpeed Insights -> Evidence + summary
  grounding.py      the two mechanical grounding tests
  agents.py         prompts, profiler, specialists, lead, fallback ranking, model routing
  pipeline.py       the LangGraph graph and the stage decorator
  service.py        background jobs, progress events, report storage
  api.py            HTTP endpoints and the event stream
  report_md.py      Markdown export
  report_pdf.py     PDF export
  observability.py  Logfire, logging, metrics
  main.py           entry point
  static/           index.html, app.css, app.js, icon.svg
  fonts/            DejaVu fonts for the PDF (with their licence)
evals/              AI quality evals: cases, evaluators, runners, saved results
tests/              unit tests, golden-file regression tests, fixtures
.claude/agents/     the two dev-time agents (optimizer, browser QA)
design/DESIGN.md    the visual design record
docs/               these pages and the sample output
```

About 3,100 lines of Python in `src/`, 1,000 lines of HTML, CSS and JavaScript, and 1,100 lines of evals.

## Design decisions and their cost

| Decision | Benefit | Cost |
|---|---|---|
| Code observes, AI interprets | findings can be checked mechanically; scores are reproducible | the AI cannot notice anything the checks and the page text do not expose |
| No headless browser | fast, deterministic, easy to test | only the first page gets a rendered view, and only through Google |
| Each specialist sees only its dimension | small, focused prompts; parallel | two specialists can contradict each other; the lead is told to resolve it |
| LangGraph for nine nodes | adding a stage or a specialist is a few lines; progress streaming is built in | a second framework to learn; plain `asyncio` would also work at this size |
| In-memory jobs, JSON files | nothing to install | single process; no auth, rate limit or concurrency cap |
| Claude pinned to Anthropic's endpoint on OpenRouter | retries keep their signed thinking blocks | no automatic failover to another host |
