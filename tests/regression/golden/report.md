# Web audit: https://northwind.test/

_2026-01-01 00:00 UTC · 2 page(s) · 10 verified finding(s)_

**What this site is for (inferred by AI from the site):** Start a subscription.

- Business: Stub coffee roastery
- Audience: People who drink coffee at home
- Main goal: signups

Stub summary of 10 findings.

## Scores (automated checks, not AI)

| Dimension | Pane's HTML checks | Pass | Warn | Fail | Lighthouse (first page) | Findings |
|---|---|---|---|---|---|---|
| seo | 62 | 7 | 4 | 3 | 92 | 3, worst medium |
| accessibility | 42 | 5 | 2 | 5 | 81 | 3, worst medium |
| performance | 76 | 10 | 1 | 3 | 46 | 3, worst medium |
| content | n/a | 0 | 0 | 0 | n/a | 1, worst medium |

## Fix first

1. **Fix meta-description** (F1): Stub rationale.
2. **Fix h1** (F2): Stub rationale.
3. **Fix indexable** (F3): Stub rationale.

## Findings

### F1 · Fix meta-description

seo · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.seo.meta-description` (https://northwind.test/): No meta description found.

### F2 · Fix h1

seo · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.seo.h1` (https://northwind.test/): No <h1> on the page.

### F3 · Fix indexable

seo · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p2.seo.indexable` (https://northwind.test/about): Page asks search engines not to index it (noindex).

### F4 · Fix lang

accessibility · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.a11y.lang` (https://northwind.test/): <html> has no lang attribute.

### F5 · Fix image-alt

accessibility · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.a11y.image-alt` (https://northwind.test/): 2 of 6 images have no alt attribute.

### F6 · Fix form-labels

accessibility · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.a11y.form-labels` (https://northwind.test/): 1 of 3 form fields have no programmatic label.

### F7 · Fix compression

performance · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.perf.compression` (https://northwind.test/): HTML is served without gzip/brotli compression (no Content-Encoding header).

### F8 · Fix image-dimensions

performance · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.perf.image-dimensions` (https://northwind.test/): 4 of 6 images lack width/height, which can cause layout shift while they load.

### F9 · Fix lazy-images

performance · severity **medium** · effort low · observed · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.perf.lazy-images` (https://northwind.test/): 2 of 3 images after the first three do not use loading="lazy".

### F10 · Opening line buries the offer

content · severity **medium** · effort low · inferred · confidence 80%

**Observed:** Seen in the cited evidence.

**Why it matters:** Stub impact.

**Do this:** Stub fix.

**How to check it worked:** Stub check.

**Evidence:**
- `p1.content.page-text` (https://northwind.test/): All 371 characters of visible text, in source order.

## Limitations

- 2 page(s) were audited; the rest of the site was not visited.
- What the business is and what its site is for was inferred by AI from the pages, not confirmed by anyone. Priorities rest on that reading; state the goal in the form to set it yourself.
- Checks with ids starting p1, p2… read the HTML and headers the server returns, without running JavaScript. Rendered behaviour (Core Web Vitals, colour contrast) comes only from Google PageSpeed Insights, which measured the first page once on an emulated mid-range phone; other pages were not measured that way, and lab numbers vary from run to run.
- The response time under Evidence is one request from the machine running this tool.
- Scores are a weighted pass rate of the automated checks listed under Evidence. They are not produced by the AI and are not comparable to Lighthouse scores.
