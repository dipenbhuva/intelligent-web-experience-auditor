# Pane — design record

Short record of the visual decisions, following the
[no-slop-design](https://github.com/agshinrajabov/no-slop-design) workflow in Standard mode, cut down
to what a one-screen internal tool needs. The test applied to every choice: *was this chosen, or did
it happen?*

## Brief

- **Product:** a tool that audits a public website and shows the evidence behind each finding.
- **User:** a web engineer, QA or content lead who will act on the report, in a long desktop session; sometimes on a phone in a meeting.
- **Top job:** type a URL, get a ranked list of fixes they can trust.
- **The one thing to remember:** every claim is attached to something you can check.
- **Surface mode:** Operate. **Register:** R2 Composed. **Interaction depth:** I3 (the audit form is the signature interaction; its result is the report).
- **Primary language:** English. No market research was run: this is an assessment tool with no competitors to converge on, and the time went to the audit itself.
- **Anti-attributes:** dashboard-of-cards, "AI" sparkle, purple gradients, unexplained scores.

## Direction: the inspection pane

**Anchor type:** type as image. The hostname being audited is set at poster scale as a repeating
field behind everything, in the monospace face used for all site-derived data. It updates as you
type. The interface is sheets of frosted glass laid over that field: you look at the site *through*
the pane.

**Requested by the brief:** glassmorphism. The skill lists glass on ordinary cards as a tell
("earned only over real material, for layering"), so the tension is resolved rather than ignored:

- The glass always has real material behind it (the typographic field), so the blur does visible work.
- Glass is exactly one layer deep. Nothing translucent sits inside a panel; inner grouping uses
  whitespace, hairlines and a flat tinted well.
- No text sits directly on the field. Body copy is always on a panel.
- `prefers-reduced-transparency`, `prefers-contrast: more` and browsers without `backdrop-filter`
  get solid surfaces.

## System

| Decision | Value | Reason |
|---|---|---|
| Hue | one hue, OKLCH 172° (mineral green) for field, neutrals and action | not the blue/indigo default; green reads as "inspection passed" without borrowing a brand |
| Action colour | a step on the same scale (`--green-700`), solid, no gradient | accent comes from the brand hue |
| Typeface | IBM Plex Sans for UI, IBM Plex Mono for anything copied from the audited site | engineered, legible at small sizes; mono marks "this is the site's data, not our words" |
| Radius | panel 22px > inner well 12px > control 10px | hierarchy, inner = outer minus padding |
| Spacing | 6px rhythm | looser than a 4/8 grid so dense findings can breathe |
| Severity and status | always a word; colour is secondary | never colour-only |
| Motion | one indeterminate sweep on a running stage; 140ms colour transitions | motion only reports state; removed under reduced motion |
| Tokens | every colour, size and radius is a custom property on `:root`, light and dark via `light-dark()` | no literal values in components |

Layout choices that are not the template: scores are one ruled row, not four cards; findings are
separated by hairlines, not boxed; the pipeline is drawn as the actual graph (two steps, four
parallel agents, one lead) and doubles as the progress indicator.

## Review of record

- `slop_lint.py` on `src/web_auditor/static/`: grade B. Remaining hits are **glassmorphism** (earned because
  the brief asked for it, see above) and **marquee** (a false positive: it is the busy indicator on a
  running pipeline stage, shown only while that stage runs, and removed under reduced motion).
- `contrast.py`: all text/control pairs measured at WCAG AA or better in both modes against the
  darkest surface they can sit on (lowest: placeholder 5.5:1, severity labels 6.2–6.7:1).
- Rendered and looked at: 1440px light and dark, 390px and 320px. No horizontal scroll at either
  phone width (measured `scrollWidth == clientWidth`); tables reflow into stacked records.
- Not done: competitor profiling, moodboard, DTCG token build, `crit_board.py` scoring. Fonts load
  from Google Fonts; offline, the stack falls back to Helvetica/Menlo.
