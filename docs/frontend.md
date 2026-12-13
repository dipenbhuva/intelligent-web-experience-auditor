# Frontend

One static page served by the same FastAPI process. No framework, no bundler, no build step.

| File | Lines | Role |
|---|---|---|
| `static/index.html` | about 95 | the shell: bar, form, pipeline panel, an empty report container |
| `static/app.js` | about 510 | everything dynamic: starting an audit, live progress, rendering the report |
| `static/app.css` | about 435 | design tokens and all styles |
| `static/icon.svg` | | favicon that follows light and dark mode |

## How it talks to the backend

1. **Start.** The form posts `{url, max_pages, goal}` to `/api/audits`. A `422` shows the server's message inline and returns focus to the field.
2. **Follow.** The page opens an `EventSource` on `/api/audits/{id}/events`. Each `progress` event updates one stage card. The address bar becomes `?audit={id}` so the audit can be reloaded or shared.
3. **Render.** On `done` it fetches `/api/audits/{id}` once and builds the report. On `failed` it shows "Audit stopped" with the server's reason and settles any stage still marked as running.
4. **Reopen.** Loading `?audit={id}` fetches the job directly. For an audit still in memory the stage results are replayed from its stored events; for one loaded from disk the pipeline panel stays hidden.

## What the report shows

In order:

1. **Summary panel**: the host, counts, the business block ("What this site is for, as the AI read it" or "as you stated", with the quotes behind it), the AI-written summary, export buttons, and one card per dimension.
2. **Score cards**: Pane's score from its HTML checks, Google's Lighthouse score for the same area, and the count and worst severity of findings, so no number is read alone. Content says "Not scored".
3. **Google PageSpeed Insights**: four Lighthouse category scores, a table of lab and real-user metrics, a link to the full report on pagespeed.web.dev.
4. **Fix first**: the lead's top five with a reason each.
5. **Findings**: filterable by dimension. Each has What was seen, Why it matters, What to change, How to check it, an optional verified quote, and an Evidence disclosure with status, id, page link, summary and source excerpt.
6. **Evidence**: every observation, including what passed.
7. **Run details**: model, time, tokens and "sent back" count per agent, and the list of what the audit did not look at.

## Rendering untrusted content

Titles, snippets, quotes and URLs come from third-party websites and from model output. The page
builds the DOM only with `createElement` and `textContent` through one small helper, `h()`. There
is no `innerHTML` anywhere in `app.js`. Links to audited pages are only made clickable when they
start with `http://` or `https://`. The QA agent checks on every run that a rendered report
contains no script, iframe or inline event handler.

## Design

The full record, including what was rejected, is in [`design/DESIGN.md`](../design/DESIGN.md).

- **Direction.** The audited site's hostname is set at poster scale as a repeating field behind everything, and the interface is sheets of frosted glass over it. The field updates as you type.
- **Glass with a reason.** Glass was requested; the no-slop-design guidance treats glass on ordinary cards as decoration. The resolution: the blur always has real material behind it, glass is one layer deep (nothing translucent inside a panel), and no text sits directly on the field.
- **One hue.** OKLCH hue 172 (mineral green) carries the field, the neutrals and the action colour. No gradient buttons, no accent borrowed from another hue.
- **Type.** IBM Plex Sans for the interface; IBM Plex Mono for anything copied from the audited site, so the reader can tell the site's data from the tool's words.
- **Tokens.** Every colour, size, radius and duration is a custom property on `:root`. Light and dark modes use `light-dark()`; nothing is duplicated.
- **Meaning is never colour alone.** Severity and status are always a word; colour is secondary.

## Accessibility and robustness

| Concern | What is done |
|---|---|
| Keyboard | skip link, visible focus ring, logical tab order; Enter submits |
| Screen readers | labelled form fields, `role="alert"` on form errors, a live region for run status, `aria-pressed` on filters |
| Contrast | every text and control pair measured at WCAG AA or better in both modes |
| Motion | one progress sweep on a running stage; removed under `prefers-reduced-motion` |
| Transparency | solid surfaces under `prefers-reduced-transparency`, `prefers-contrast: more`, or without `backdrop-filter` |
| Small screens | no sideways scroll at 390 and 320 px; tables reflow into labelled rows; the bar's links scroll and fade at the edge |
| Print | a print stylesheet; the PDF export is the better route |

## Limits

- Fonts load from Google Fonts; offline, the stack falls back to system fonts.
- There are no automated browser tests in the repository. Browser behaviour is checked by the `qa-browser` agent and by headless-Chrome measurements during the build.
- The page needs JavaScript.
