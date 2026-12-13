# Pane — an evidence-grounded web experience auditor

Submission for **Challenge 1: Intelligent Web Experience Auditor** (Qualified Digital, Applied AI Engineering).

Type in a public URL. Pane reads up to five pages, runs 26 fixed checks on the HTML, asks Google
PageSpeed Insights for a real-browser Lighthouse run, works out what the business is for, and then a
team of AI agents explains what is broken, why it matters to that business, and what to fix first.
Every finding links to the observation it rests on, and a finding that cites something that is not
on the site is rejected before it reaches the report.

![The report for qualifiedigital.com](docs/screenshots/04-report-summary.png)

Full documentation is in [`docs/`](docs/README.md). This page covers the seven things the
submission guide asks for.

## 1. How to run it locally

**Dependencies:** [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 and everything else) and one LLM key.

```bash
uv sync                  # install dependencies
cp .env.example .env     # then add your key(s)
uv run web-auditor       # open http://127.0.0.1:8000
```

**Environment variables** (all in `.env.example`):

| Variable | Needed | Purpose |
|---|---|---|
| `OPENROUTER_API_KEY` | yes, or the next row | route to the models |
| `ANTHROPIC_API_KEY` | alternative | leave the OpenRouter key empty and set the two model variables to `anthropic:…` names |
| `PAGESPEED_API_KEY` | recommended | free Google key. Without it the shared quota is often used up; the audit still completes and says PageSpeed was unavailable |
| `LOGFIRE_TOKEN` | optional | sends traces, logs and metrics to a Logfire dashboard; without it they stay local |
| `AUDITOR_SPECIALIST_MODEL`, `AUDITOR_SYNTHESIS_MODEL` | optional | default Claude Sonnet 5.5 and Claude Opus 5.5 |

**Tests** need no key and no network:

```bash
uv run pytest                      # 168 tests, well under a minute
uv run ruff check src tests evals
uv run python -m evals.headline    # optional: AI quality evals with real models, about $1
```

## 2. Approach

**Scope.** A website audit fails in two ways: it misses things, or it says things nobody can
verify. Lighthouse already covers much of the first, so Pane uses it as an input. I scoped to the
second: an audit a web team can trust enough to act on, that says why each problem matters to
*their* business and what to do first.

**The rule that shapes everything:** code observes, AI interprets, code verifies.

| Step | Done by | Output |
|---|---|---|
| Observe | 26 fixed checks plus Google PageSpeed | evidence items with stable ids (`p1.a11y.image-alt`, `psi.perf.lcp`) |
| Score | plain code | weighted pass rate per dimension; the model never produces a number |
| Understand the business | one agent, or the user's stated goal | what the site is for, with quotes from the site |
| Interpret | four specialist agents in parallel | findings: what was seen, why it matters to this business, what to change, how to check it |
| Verify | plain code | cited ids must exist and quotes must be on the site, or the answer is sent back |
| Prioritise | one lead agent | summary and top five, ranked by harm to the business goal |

```
                     ┌─▶ pagespeed ──┐
 URL ──▶  crawl  ────┤               ├─▶ inspect ──▶ [ seo | accessibility | performance | content ] ──▶ synthesize ──▶ report
(+ goal)             └─▶ profile ────┘   26 checks            four agents in parallel                    rank, summarise
```

**Stack and why.**

| Choice | Why | Trade-off |
|---|---|---|
| FastAPI and one static page, no build step | one command to run; the interesting code is the audit | no component framework |
| LangGraph for orchestration, Pydantic AI for agents | declared order and parallelism with streaming; typed, validated model output with retries | two frameworks; plain `asyncio` would also work at this size |
| httpx and BeautifulSoup, plus PageSpeed for the rendered view | fast, deterministic, nothing to install | only the first page gets a rendered run |
| Sonnet for the five narrow calls, Opus for the one ranking call | cost where it matters | about 69k tokens and 56 seconds for a three-page audit |
| In-memory jobs and JSON files | no database | single process |
| Logfire | one trace per audit down to each model call | optional; works offline |

More: [architecture](docs/architecture.md), [multi-agent system](docs/multi-agent-system.md),
[backend](docs/backend.md), [frontend](docs/frontend.md), [PageSpeed](docs/pagespeed.md),
[observability](docs/observability.md).

## 3. Assumptions and gaps

- **Scope grew past the brief.** The core slice is the crawl, checks, four specialists, grounding and report. PageSpeed, the business profile, PDF export, Logfire and the evals were added after that worked. <!-- Edit this line to say how your time was actually spent. -->
- **Evidence does not yet fully support every claim.** A model grader judged four of the five top findings on the demo site only *partly* supported by their citations (for example calling something a "button" when the cited text does not show the element type). No person has reviewed those grades.
- **No JavaScript is run by Pane itself.** Rendered behaviour comes only from PageSpeed, for the first page only. Lab numbers move: six runs of the demo site gave a performance score between 64 and 95.
- **Two sets of scores.** Pane's is a pass rate of its own 26 HTML checks; Lighthouse's is Google's, for one page. They differ in both directions (accessibility 26 vs 83 on the demo site). Each score card shows both. Content is deliberately unscored.
- **Business impact is qualitative.** There is no analytics or revenue data, so "why it matters" is reasoning, never a number. An inferred goal is one model's reading of up to five pages; the report shows it and asks you to correct it.
- **Checks are heuristics** with fixed thresholds ("images after the first three should be lazy").
- **At most five pages**, the first same-site links in document order. No sitemap.
- **Run it locally only.** In-memory jobs, no auth, no rate limit, no cap on concurrent audits. The private-address guard does not cover DNS rebinding.
- **Nothing is mocked in the app.** Tests replace the models and the network with stubs; the evals use real models on saved pages.
- **Not re-verified after the last fixes:** browser QA and the eval runs predate the final round of changes.
- Smaller rough edges: the PDF prints emoji and non-Latin scripts as `?`; fonts load from Google Fonts; `logfire.instrument_fastapi()` is replaced by the plain OpenTelemetry middleware because of a version clash; Claude models are pinned to one host on OpenRouter, so there is no automatic failover.

## 4. Test input

- **Public site:** <https://qualifiedigital.com/>. Its `robots.txt` allows it; the home page, `/services/` and `/products/` were read.
- **Also run through the UI:** python.org, books.toscrape.com, gov.uk and example.com ([build log](docs/build-log.md)).
- **Fixtures for tests and evals:** [`tests/fixtures/sample_site/`](tests/fixtures/sample_site), a small page with deliberate defects, and [`evals/cases/`](evals/cases), synthetic pages that each isolate one way the AI can go wrong.

## 5. Proof it works

Sample output from the demo run (3 pages, 96 observations, 19 verified findings, 56 seconds):
[PDF](docs/sample-report.pdf) · [Markdown](docs/sample-report.md) · [JSON](docs/sample-report.json)

| | |
|---|---|
| ![Form](docs/screenshots/01-form-filled.png) Enter a URL and, optionally, what the site is for | ![Running](docs/screenshots/02-agents-running.png) Four agents working in parallel |
| ![PageSpeed](docs/screenshots/04b-pagespeed.png) Google PageSpeed scores and metrics | ![Fix first](docs/screenshots/05-fix-first.png) Priorities ranked against the business goal |
| ![Finding](docs/screenshots/06-finding-with-evidence.png) A finding with its evidence open | ![Run details](docs/screenshots/07-run-details.png) Cost per agent, and what was not looked at |

Full page: [`08-full-report.png`](docs/screenshots/08-full-report.png). On a phone: [`09-phone.png`](docs/screenshots/09-phone.png).

What was checked, and how:

- **168 automated tests**, including golden-file regression tests that pin the whole pipeline's output.
- **Four AI evals** with real models ([details](docs/testing-and-evals.md)): evidence supports the claim (1 supported, 4 partly, 0 unsupported of 5, model-graded); goal-aware ranking (the AI lead ranked a missing wholesale path #1 of 19 where severity-then-effort ranked it #7); a fixed defect disappears from the report (3 of 3); recommendations are actionable (3 of 3, model-graded).
- **Three browser QA runs in real Chrome**, the last across four different sites, plus a check that traces, logs, metrics and eval runs arrive in Logfire.
- Two observations in an earlier demo report (no `<h1>`, no meta description) were re-checked by hand with `curl`.

## 6. How AI is used

**Inside the app**

- A **profiling agent** reads the site and states what the business is and what the site must get a visitor to do.
- **Four specialist agents** (search visibility, accessibility, performance, content) turn observations into findings with business impact, a concrete fix and a way to check it.
- A **lead agent** ranks across all of them against the business goal and writes the summary.
- Where AI can be wrong, code checks it: cited ids, quotes, output schema, and a rule-based fallback if an agent fails.

**While building**

Built with Claude Code as a small team of agents:

| Agent | Job | Guard rail |
|---|---|---|
| Builder (main session) | wrote the app, tests, UI and docs from my scope and constraints | claims in this README were run, not assumed |
| [`complexity-optimizer`](.claude/agents/complexity-optimizer.md) | reviews the builder's Python for time and space complexity | must measure before editing; may not touch tests or golden files |
| [`qa-browser`](.claude/agents/qa-browser.md) | drives the running app in real Chrome through a written plan | reports only what it saw; cannot edit code |

The optimizer cut text extraction on a 2 MB page from 45 s to 6 s and reported seven bugs. The
three QA runs led to 18 fixes. All are listed in the [build log](docs/build-log.md). UI direction
followed the [no-slop-design](https://github.com/agshinrajabov/no-slop-design) skill
([design record](design/DESIGN.md)).

## 7. With more time

1. Have a person grade the evidence review and measure agreement with the model grader; cite link and button evidence alongside page text so the "partly supported" findings close.
2. Render every audited page in a headless browser (Playwright with axe-core), not just the first one through PageSpeed, and keep a screenshot as evidence.
3. Repeat each eval several times and run them in CI on any prompt or model change.
4. Check the AI summary sentence by sentence against the findings, the way findings are checked against evidence.
5. Diff two audits of the same site to show what was fixed and what regressed.
6. Sitemap-driven page selection and template detection, so one finding covers "all product pages".
7. A persistent job store, a queue, a concurrency cap, then auth and rate limits, before this runs anywhere shared.
8. Export findings as GitHub or Jira issues.
