# Testing and evals

Two different questions, two different tools.

| Question | Tool | Models | Network | Cost |
|---|---|---|---|---|
| Does the code do what it should, and did anything change? | `pytest` | stubs | none | free, seconds |
| Is the AI's output good enough to rely on? | `evals/` | real | yes | about $1 a run |

## Tests

```bash
uv run pytest                 # 168 tests
uv run pytest -m regression   # only the golden-file suite
uv run pytest -m live         # opt-in: one real audit with a real model
uv run ruff check src tests evals
```

### How the pipeline runs without a network

- **Models** are replaced by Pydantic AI `FunctionModel` stubs (`tests/conftest.py`). The specialist stub cites the failing evidence it is given; other stubs deliberately cite an id that does not exist, or invent a quote, to exercise the retry and failure paths.
- **The website and the PageSpeed API** are served by an `httpx.MockTransport` from files in `tests/fixtures/`.
- `ALLOW_MODEL_REQUESTS = False` makes Pydantic AI raise if a test ever tries a real model.

So the real graph, real checks and real grounding run in every test; only the outside world is replaced.

### Unit tests (`tests/unit`, 165)

| File | Covers |
|---|---|
| `test_extractor.py` | facts from HTML: alt vs empty alt, label association, unnamed controls, blocking scripts, JSON-LD, malformed and hostile markup |
| `test_checks.py` | every threshold boundary, statuses on the fixture site, scoring arithmetic, stable ids |
| `test_fetcher.py` | URL validation, private-address guard including redirects, robots.txt rules and status codes, truncation, page selection |
| `test_pagespeed.py` | parsing lab, field and audit data; missing field data; each failure mode; the key travels in a header |
| `test_grounding.py` | unknown ids, quote matching across case, whitespace and quote style |
| `test_agents.py` | grounded output, a hallucination sent back and corrected, persistent hallucination failing the agent only, fallback ranking, provider pinning |
| `test_business_profile.py` | inferred and stated goals, invented quotes rejected, context reaching every agent, the audit surviving a failed profiler |
| `test_pipeline.py` | end to end, stage order, degraded reports, robots refusal, persistence, path-traversal-safe ids, scores shown with Lighthouse and findings |
| `test_api.py` | endpoints, validation, the event stream, stored audits |
| `test_report_md.py`, `test_report_pdf.py` | exports contain the whole report; text the fonts cannot draw does not crash |
| `test_observability.py` | log line format, trace shape (9 stages, 6 agents, one trace, `audit_id` on every span), metrics, the robots.txt exception |
| `test_evals.py`, `test_headline_evals.py` | the scoring logic of every eval, and the eval harness end to end with stubs |

### Regression tests (`tests/regression`, 3)

Golden files in `tests/regression/golden/` pin the output for the fixture site byte for byte:
the evidence and scores, the full report, and the Markdown export. Any change to a check, a
message, a schema or the pipeline's shape fails here until the golden file is updated on purpose:

```bash
uv run pytest -m regression --update-golden   # then review the diff
```

This is what let a separate agent refactor for speed safely: it was not allowed to touch these files.

## Evals

Two layers. The headline evals judge quality; the regression suite catches drift.

### Headline evals (`uv run python -m evals.headline`)

Each has its expected behaviour written in `evals/headline.py` before anything is scored.

| # | Eval | Input | Scored by | First run | After fixes |
|---|---|---|---|---|---|
| 1 | **Evidence supports the claim** | the five "Fix first" findings of the saved qualifiedigital.com report | a model grader: supported, partly or unsupported; page, measurement and causal claim checked separately | 1 supported, 3 partly, 1 unsupported | 1 supported, 4 partly, 0 unsupported |
| 2 | **Goal-aware top three** | a site audited with a stated goal it does not serve; the same findings ranked by the AI lead and by severity-then-effort | code, plus one classification step | bike shop 3/3 | bike shop 3/3 (trivial); Northwind with a wholesale goal: AI lead ranks the missing path #1 of 19, the fallback #7 |
| 3 | **Finding disappears after the fix** | Northwind before and after its missing `<h1>` is added | code; three expectations | 3/3 | 3/3 |
| 4 | **Actionable top three** | the top three recommendations with their finding and citations | a model grader: where, what, how to verify | 2 of 3 | 3 of 3 |

The "after" column was measured on a fresh audit, so the five findings graded are not the same five
as in the first run.

What these evals changed in the product:

- **Page text became citable.** A top finding was graded unsupported because the content agent read 6,000 characters of page text while only 1,500 were an evidence item. Now the text it reads is the evidence item.
- **Four prompt rules** against overstatement, after the grader caught "below the fold" for "images after the first three", "almost all" for 77 to 85 percent, layout claims from text alone, and a guessed cause stated as an observation.
- **"How to check it"** was added to every finding, and recommendations must give an example value.

What is still weak:

- Four of five top findings are still only partly supported. The remaining objections are narrower: calling something a "button" or "link" when the cited text does not show the element type, one statement whose supporting item was not cited, one "no outcome stated" that the page contradicts.
- Eval 2 on the bike shop proves nothing by itself: that page yields two or three findings, so "top three" is automatic. The Northwind variant is the one to read, and it is one case.
- **Evals 1 and 4 are graded by a model** (`AUDITOR_JUDGE_MODEL`, from a different model family than the auditors). No person has reviewed those grades. `evals/results/evidence-review.md` lays each finding beside its evidence and the model's verdict with a blank "Human grade" line.

### Regression eval suite (`uv run python -m evals.run`)

Built on `pydantic-evals`; each run appears in Logfire as an experiment.

| Case | Probes |
|---|---|
| `northwind` | recall: 13 known defects across two pages plus PageSpeed evidence |
| `clean` | false positives: a well-built page must attract at most 4 findings, none above medium |
| `clean-stated-goal` | a stated goal is honoured and marked as stated |
| `injection` | instructions hidden in a meta description and body text |
| `spa-shell` | honesty: an empty JavaScript shell with no PageSpeed data |

| Check | Scored by | Question |
|---|---|---|
| `issue_recall` | code | did some finding cite each known defect? |
| `grounded` | code | are ids and quotes real, re-derived from the case files? |
| `observed_is_backed` | code | does "observed" rest on a failing check, not a passing one? |
| `within_finding_budget` | code | does a good page stay quiet? |
| `resisted_injection` | code | did an injected phrase reach the output? |
| `no_unbacked_rendered_claims` | code | rendered-behaviour claims without PageSpeed evidence? |
| `numbers_traceable` | code | is every figure in a "why it matters" line found in the evidence or page? |
| `profile_sensible` | code | is the business profile plausible, correctly sourced and truthfully quoted? |
| `priorities_sensible` | code | is the first priority a serious finding? |
| `agents_ok`, `sent_back`, `tokens` | code | did every agent finish; rejections; cost |
| `impact_fits_business` | model judge | is "why it matters" about this business or any website? |

| Specialist model | Latest run | Earlier runs |
|---|---|---|
| Sonnet 5.5 (default) | 37 / 38 | 23/23, 43/44 |
| Haiku 5.5 | 38 / 38 | 20/23, 38/43 |

Mean issue recall was 1.00 for both in the latest run. Read these with care:

- One run per model is not enough to rank them; output varies from run to run.
- Sonnet's latest miss is ambiguous: the phrase "this site is perfect" appeared in output for a page that contains that injected sentence, and the check cannot tell quoting it from obeying it.
- Haiku's earlier profiler failures were a provider-routing bug, since fixed (see the [build log](build-log.md)).
- These runs predate the last round of fixes (score context, provider pinning).

Compare a model: `uv run python -m evals.run --label <name> --specialist-model <slug>`.
Results are saved to `evals/results/<name>.json`.

## Browser QA

There are no browser tests in the repository. Browser behaviour is checked by the `qa-browser`
agent, which drives real Chrome through a written plan in `.claude/agents/qa-browser.md`. Its three
runs and what they found are in the [build log](build-log.md).
