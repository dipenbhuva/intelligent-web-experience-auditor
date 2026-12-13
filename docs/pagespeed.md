# Google PageSpeed Insights

## Why it is here

Pane's own checks read the HTML the server sends and never run JavaScript. That leaves out
everything that only exists once a page is rendered: Core Web Vitals, colour contrast, touch-target
size, what blocks rendering. PageSpeed Insights loads the page in a real, emulated mobile Chrome
with Lighthouse and, where Google has enough traffic on record, adds real-user data from the Chrome
UX Report. Using it gives the audit a rendered view without installing or running a browser.

It is the same service as <https://pagespeed.web.dev>, called through its API.

## The request (`pagespeed.py`, `fetch_pagespeed`)

```
GET https://www.googleapis.com/pagespeedonline/v5/runPagespeed
    ?url=<first page>&strategy=mobile
    &category=performance&category=accessibility&category=best-practices&category=seo
X-Goog-Api-Key: <PAGESPEED_API_KEY>
```

- One call per audit, for the first page only. It takes 10 to 40 seconds.
- The key is sent in a header, not the query string, so it never appears in a traced or logged URL.
- It starts only after the crawl has succeeded, and runs alongside the business profiler.
- Without a key the call uses Google's small shared quota, which is often used up.

## What is taken from the response (`parse_pagespeed`)

A pure function, tested against a saved response in `tests/fixtures/pagespeed.json`.

| From the response | Becomes | Evidence ids |
|---|---|---|
| Lighthouse category scores (0 to 100) | the four numbers in the PageSpeed panel and beside each score card | `psi.perf.score`, `psi.a11y.score`, `psi.seo.score` |
| Lab metrics from this one run | LCP, CLS, Total Blocking Time, First Contentful Paint, Speed Index | `psi.perf.lcp`, `psi.perf.cls`, `psi.perf.tbt`, `psi.perf.fcp`, `psi.perf.speed-index` |
| Real-user data, 75th percentile over 28 days | LCP, Interaction to Next Paint, CLS, each rated fast, average or slow | `psi.perf.field-lcp`, `psi.perf.field-inp`, `psi.perf.field-cls` |
| No real-user data available | one info item saying so | `psi.perf.field-data` |
| Failing Lighthouse audits per category | the six heaviest-weighted per category, with up to three offending elements or URLs | `psi.perf.<audit>`, `psi.a11y.<audit>`, `psi.seo.<audit>` |

Status follows Lighthouse's own bands: 90 and above is pass, 50 to 89 warn, below 50 fail.
Performance audits with neither a figure nor a culprit are left out, since a reader could not act
on them.

## How the agents use it

- PageSpeed evidence is merged with the HTML checks before the specialists run, tagged with the matching dimension, so the performance specialist sees Lighthouse's performance items, and so on. "Best practices" has no matching dimension and is shown as a score only.
- The prompt tells agents that claims about rendered behaviour are allowed **only** when a `psi.` item backs them, and only for the page it measured.
- When Lighthouse and an HTML check disagree, agents are told to say so. In the sample report the missing meta description is confirmed by both.
- The grounding validator treats `psi.` ids like any other: an agent cannot cite one that does not exist.

## How it affects scores

It does not. PageSpeed evidence has weight 0, so Pane's score stays a statement about Pane's own
checks. Instead each score card shows Lighthouse's number for the same area next to Pane's, and
the lead agent must give both when they are 15 points or more apart. The two measure different
things and differ in both directions: on the demo site accessibility is 26 from Pane's checks
across three pages and 83 from Lighthouse on one; on gov.uk performance was 90 and 77.

## When it is unavailable

PageSpeed is optional by design. Any failure becomes a line under "What this audit did not look
at" and the audit continues on HTML checks alone.

| Situation | What the report says |
|---|---|
| Quota used up (`429`) | Google's quota for this key is used up; without a key, a hint to set `PAGESPEED_API_KEY` |
| Timeout | it did not answer within the limit |
| Other HTTP error or unreadable response | the status, or that the response could not be read |
| `AUDITOR_PAGESPEED=false` | the stage shows "Turned off" |

Without PageSpeed evidence the agents may not make any rendered-behaviour claim, and the
limitation text says Core Web Vitals and colour contrast were not assessed.

## Things to keep in mind

- **Lab numbers move.** Six runs of the demo site over a few hours gave a performance score between 64 and 95. The report says it is one run.
- **One page only.** Other pages are not measured this way.
- **Field data is often missing** for low-traffic URLs; the demo site has none.
- **The audited URL is sent to Google.**

## Getting a key

Google Cloud Console → enable "PageSpeed Insights API" → Credentials → Create credentials → API
key. Restrict it to that API. Put it in `.env` as `PAGESPEED_API_KEY`.
