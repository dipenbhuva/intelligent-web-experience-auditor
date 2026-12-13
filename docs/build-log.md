# Build log

What the two dev-time agents and the evals found while this was being built, and what changed
because of it. Kept because the fixes are easier to trust when the failures are on record.

## The optimizer agent

`complexity-optimizer` read every module, benchmarked on synthetic inputs (pages up to 2 MB, 5,000
links), made four edits in three files and left the rest alone with reasons. All tests passed
before and after, and it was not allowed to touch the golden files. Timings are from a busy
laptop, so read the ratios.

| Where | Before | After | Measured |
|---|---|---|---|
| `extractor.py`, visible text | removing each `<script>`, `<style>` or `<svg>` made BeautifulSoup rescan the parent's children: quadratic on flat pages | one walk that steps over those subtrees; the tree is not mutated | 2 MB page: 45.4 s → 6.4 s; 20,000 sibling nodes: 51 s → 5 s |
| `grounding.py`, `normalize` | `str.translate` plus a regex | `str.replace` per typographic character plus `split`/`join` | grounding corpus for 5 × 2 MB pages: 1.72 s → 0.21 s |
| `pipeline.py`, inspect stage | checks, scoring and corpus building on the event loop | the same calls in a worker thread | longest event-loop stall: 946 ms → about 90 ms |
| `pipeline.py`, page selection | links × robots rules on the event loop | the same call in a worker thread | stall with 5,000 disallowed links: 910 ms → 69 ms |

It proved equivalence by comparing old and new output on the fixtures and on 20,000 fuzzed documents.

It also reported bugs it noticed while reading. Fixed afterwards, each with a test:

- deeply nested JSON-LD crashed the audit (`RecursionError`)
- `maximum-scale=10` was read as zoom being blocked
- `example.com/?next=https://…` was rejected as a URL
- icon-only `<a href="#">` links were never flagged
- the progress stream for a stored audit never ended
- a page of exactly the size cap was called truncated
- one corrupt report file shortened the "earlier audits" list

Still open from its list: DNS rebinding in the private-address guard, no size cap on `robots.txt`,
a slow path on deliberately hostile nesting, no cap on concurrent audits.

## Browser QA runs

### Run 1: 32 checks, 30 passed, 1 failed, 1 skipped on purpose

| Found | Fix |
|---|---|
| After a rejected audit the "Google PageSpeed" stage stayed on "Running…" | stages are settled when an audit ends; later, PageSpeed was moved to start only after a successful crawl |
| At 390 px the page was 4 px wider than the screen and three bar links were hidden | a long button label wraps; the bar links scroll instead of disappearing |
| The report sometimes opened scrolled past the summary | scroll happens after layout, without animation |
| Reopening an audit showed placeholder text in the pipeline | stage results are replayed from the stored events |
| "Earlier audits" did not include the audit that just finished | the list reloads when a report opens |

### Run 2: 41 checks, 40 passed, 0 failed, 1 skipped on purpose

Confirmed the five fixes in real Chrome, checked the PDF download, and tried three more failure
paths (unresolvable host, HTTP 500, a PDF where a page was expected). No defects. Four observations
were fixed: a dead audit link scrolls its message into view and hides the empty pipeline, "earlier
audits" shows the time, the not-HTML message no longer leaks a header parameter.

### Run 3: four different sites, then the Logfire dashboard

| Site | Goal | Time | Findings |
|---|---|---|---|
| python.org, 2 pages | inferred | 58.5 s | 17 |
| books.toscrape.com, 2 pages | stated: "Get visitors to buy a book" | 44.4 s | 15 |
| gov.uk, 1 page | inferred | 39.2 s | 8 |
| example.com, 1 page | stated: "Get developers to read the documentation" | 40.0 s | 8 |

All four produced a full report and a valid PDF with no console errors, and the business profile
was a sensible description of each site. In Logfire it found each audit's trace with durations
matching the app to a tenth of a second, the log records, all six metrics, the eval experiments,
and no API key in any span.

| Found | Fix |
|---|---|
| A stated goal appeared only as the AI's rewrite of it | the user's words are shown, with the AI's reading beneath |
| The score caption said Pane's scores are "stricter" than Lighthouse; on two sites they were more lenient | the caption says they can differ either way |
| A Pane score could read 100 beside a top finding resting only on Lighthouse evidence | each score card shows Pane's number, Lighthouse's number and the findings; the lead must give both scores when they are 15 points apart |
| Two specialists contradicted each other on example.com and both were prioritised | the lead is told to rank only the one the evidence supports; not re-tested live |
| The PDF link suggested a different file name from the server's for `www.` hosts | the server names the file |
| The audit span hung under the 2 ms request span; stage and agent spans had no `audit_id` | the audit is its own trace; `audit_id` is on every span beneath it |
| A `robots.txt` answering 404 was recorded as an error | marked as expected; other 4xx and 5xx are still errors |
| Haiku's business profiler failed with HTTP 400 | OpenRouter routed a retry to a different host, which rejected the signed thinking block; Claude models are now pinned to Anthropic's endpoint |
| The narrow bar's links were cut mid-word | they fade out at the edge |

During this run the QA agent accidentally created about two dozen empty tabs in the Logfire SQL
workbench while running a read-only query. Nothing was deleted or changed.

Browser QA has not been re-run since the fixes in this table.

## What the evals changed

See [Testing and evals](testing-and-evals.md) for the numbers. In short:

- The first "evidence supports the claim" run graded a top finding unsupported, which exposed that the content agent could describe page text it had no way to cite. The page text became an evidence item.
- The same run caught four kinds of overstatement, each now forbidden by a prompt rule.
- "Can someone act on it?" had no "verify" to grade, so findings gained a "How to check it" line.
- An over-strict judge rubric failed any impact statement containing a number; that rule moved into a code check that can tell a measured figure from an invented one.
- A missing business-context step was the gap behind "why it matters to the business", and was added with its own checks.

## Things that were wrong along the way

- The first content score was a pass rate over three counting rules and read 100 next to serious content findings. Content is now unscored.
- The first eval suite passed 23 of 23, which said more about the suite than the product. The headline evals replaced its two weakest judges.
- An early AI summary said content had been "reviewed by hand". The lead is now told nothing in the audit is done by a person.
