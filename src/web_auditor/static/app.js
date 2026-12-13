// Pane UI. No framework, no build step.
//
// Everything that comes from an audited site (titles, snippets, quotes, URLs) is untrusted, so the
// DOM is built only with createElement + textContent. There is no innerHTML anywhere in this file.

const STAGES = [
  { id: "crawl", name: "Read the site", idle: "Fetch pages, obey robots.txt", size: "wide" },
  { id: "pagespeed", name: "Google PageSpeed", idle: "Lighthouse on a phone, real-user data", size: "half" },
  { id: "profile", name: "Understand the business", idle: "AI reads what the site is for", size: "half" },
  { id: "inspect", name: "Run the checks", idle: "Fixed rules, no AI", size: "wide" },
  { id: "seo", name: "Search visibility", idle: "AI specialist" },
  { id: "accessibility", name: "Accessibility", idle: "AI specialist" },
  { id: "performance", name: "Performance", idle: "AI specialist" },
  { id: "content", name: "Content", idle: "AI specialist" },
  { id: "synthesize", name: "Prioritise", idle: "AI lead ranks the verified findings", size: "wide" },
];
const DIMENSIONS = { seo: "Search visibility", accessibility: "Accessibility", performance: "Performance", content: "Content" };
const BASIS = {
  observed: "Observed: the evidence shows this directly",
  inferred: "Inferred: reasoning beyond what the evidence shows",
};
const BACKDROP_ROWS = 6;

const $ = (id) => document.getElementById(id);

/** Create an element. `props` sets attributes (or `text`, `class`, `on*` handlers); children are nodes or strings. */
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value == null || value === false) continue;
    if (key === "text") node.textContent = value;
    else if (key === "class") node.className = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat().filter((child) => child != null && child !== false));
  return node;
}

const hostOf = (value) => {
  try {
    return new URL(value.includes("://") ? value : `https://${value}`).hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
};
const seconds = (ms) => `${(ms / 1000).toFixed(1)} s`;
const safeHref = (url) => (/^https?:\/\//i.test(url) ? url : null);

// ---------------------------------------------------------------- backdrop

function paintBackdrop(host) {
  const word = host || "your-site.com";
  const line = `${word} / `.repeat(Math.max(2, Math.ceil(60 / (word.length + 3))));
  $("backdrop").replaceChildren(...Array.from({ length: BACKDROP_ROWS }, () => h("span", { text: line })));
}

// ---------------------------------------------------------------- start an audit

async function startAudit(event) {
  event.preventDefault();
  const input = $("url");
  const errorBox = $("form-error");
  errorBox.hidden = true;
  input.removeAttribute("aria-invalid");

  if (!input.value.trim()) return showFormError("Enter the address of a public website, for example example.com.");
  $("submit").disabled = true;
  $("submit").textContent = "Starting…";
  try {
    const response = await fetch("/api/audits", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: input.value.trim(), max_pages: Number($("max-pages").value), goal: $("goal").value.trim() || null }),
    });
    const body = await response.json();
    if (!response.ok) return showFormError(describeApiError(body));
    history.replaceState(null, "", `?audit=${body.id}`);
    follow(body.id, body.url);
  } catch {
    showFormError("Could not reach the audit server. Check that it is still running, then try again.");
  } finally {
    $("submit").disabled = false;
    $("submit").textContent = "Run audit";
  }
}

function describeApiError(body) {
  if (typeof body.detail === "string") return body.detail;
  return "That address was not accepted. Enter a public http or https address.";
}

function showFormError(message) {
  $("form-error").textContent = message;
  $("form-error").hidden = false;
  $("url").setAttribute("aria-invalid", "true");
  $("url").focus();
}

// ---------------------------------------------------------------- live progress

function drawPipeline() {
  $("pipeline").replaceChildren(
    ...STAGES.map((stage) =>
      h("li", { class: `stage${stage.size ? ` stage--${stage.size}` : ""}`, id: `stage-${stage.id}`, "data-state": "waiting" },
        h("span", { class: "stage__name", text: stage.name }),
        h("span", { class: "stage__state", text: stage.idle }),
      ),
    ),
  );
}

function markStage(event) {
  const node = $(`stage-${event.stage}`);
  if (!node) return;
  const label = { started: "Running…", finished: event.detail || "Done", failed: event.detail || "Failed" }[event.state];
  node.dataset.state = { started: "running", finished: "done", failed: "failed" }[event.state];
  node.querySelector(".stage__state").textContent = label;
}

/** Once an audit has stopped, nothing is running any more, whatever the last event said. */
function settleStages() {
  for (const node of document.querySelectorAll('.stage[data-state="running"]')) {
    node.dataset.state = "waiting";
    node.querySelector(".stage__state").textContent = "Stopped";
  }
}

function showStopped(message) {
  settleStages();
  $("run").hidden = false;
  $("run-title").textContent = "Audit stopped";
  $("run-status").textContent = message || "The audit failed.";
}

function follow(auditId, url) {
  paintBackdrop(hostOf(url));
  drawPipeline();
  $("report").hidden = true;
  $("section-nav").hidden = true;
  $("run").hidden = false;
  $("run-title").replaceChildren("Auditing ", h("span", { text: hostOf(url) || url }));
  $("run-status").textContent = "Usually 30 to 60 seconds.";
  $("run").scrollIntoView({ behavior: "smooth", block: "start" });

  const stream = new EventSource(`/api/audits/${auditId}/events`);
  const finish = () => stream.close();
  stream.addEventListener("progress", (message) => markStage(JSON.parse(message.data)));
  stream.addEventListener("done", () => {
    finish();
    loadReport(auditId);
  });
  stream.addEventListener("failed", (message) => {
    finish();
    showStopped(JSON.parse(message.data).error);
  });
  stream.onerror = () => {
    // The stream ends when the job does; if it dropped early, fall back to one status request.
    finish();
    loadReport(auditId);
  };
}

async function loadReport(auditId) {
  let job;
  try {
    const response = await fetch(`/api/audits/${auditId}`);
    if (!response.ok) throw new Error(String(response.status));
    job = await response.json();
  } catch {
    $("pipeline").replaceChildren(); // no stages to show for an audit that does not exist
    $("run").hidden = false;
    $("run-title").textContent = "Audit not found";
    $("run-status").textContent = "That audit is not on this server any more. Run it again from the form above.";
    $("run").scrollIntoView({ block: "center" });
    return;
  }
  if (job.status === "running") return follow(job.id, job.url);
  // Replay what each stage did; a report loaded from disk has no events, so its pipeline stays hidden.
  drawPipeline();
  job.events.forEach(markStage);
  if (job.status === "failed") return showStopped(job.error);
  settleStages();
  $("run").hidden = job.events.length === 0;
  $("run-status").textContent = `Finished in ${seconds(job.report.duration_ms)}.`;
  $("run-title").replaceChildren("Audited ", h("span", { text: hostOf(job.report.url) }));
  renderReport(job.report);
}

// ---------------------------------------------------------------- report

function renderReport(report) {
  // Index once; every later lookup is O(1).
  const evidenceById = new Map(report.evidence.map((item) => [item.id, item]));
  const findingById = new Map(report.findings.map((item) => [item.id, item]));
  const quickWins = new Set(report.synthesis.quick_wins);

  paintBackdrop(hostOf(report.url));
  $("url").value ||= report.url;
  if (report.business?.stated_goal) $("goal").value ||= report.business.stated_goal;
  $("report").replaceChildren(
    summaryPanel(report),
    pagespeedPanel(report.pagespeed),
    prioritiesPanel(report, findingById, quickWins),
    findingsPanel(report, evidenceById, quickWins),
    evidencePanel(report),
    runPanel(report),
  );
  $("report").hidden = false;
  $("section-nav").hidden = false;
  // After layout, and without animation: a smooth scroll started while panels are still being
  // laid out can stop short of, or past, the summary.
  requestAnimationFrame(() => $("summary").scrollIntoView({ block: "start" }));
  loadRecent();
}

function panel(id, title, note, ...children) {
  return h("section", { class: "panel glass", id, "aria-labelledby": `${id}-title` },
    title && h("h2", { id: `${id}-title`, text: title }),
    note && h("p", { class: "panel__note", text: note }),
    ...children,
  );
}

function summaryPanel(report) {
  const created = new Date(report.created_at);
  const byCode = report.synthesis.source === "fallback";
  return h("section", { class: "panel glass", id: "summary", "aria-labelledby": "summary-title" },
    h("div", { class: "summary__head" },
      h("h2", { class: "summary__host", id: "summary-title", text: hostOf(report.url) }),
      h("p", { class: "summary__meta", text:
        `${report.pages.length} page${report.pages.length === 1 ? "" : "s"} read · ${report.evidence.length} observations · ` +
        `${report.findings.length} verified findings · ${created.toLocaleString()}` }),
      businessBlock(report.business),
      h("p", { class: "summary__text", text: report.synthesis.executive_summary }),
      h("p", { class: "summary__source", text: byCode
        ? "Written by code: the AI summary step did not complete."
        : "Summary written by AI from the verified findings below." }),
      h("div", { class: "summary__actions" },
        h("a", { class: "button", href: `/api/audits/${report.id}/report.pdf`, download: true, text: "Download PDF report" }),
        h("button", { class: "button button--quiet", type: "button", onclick: (event) => copyMarkdown(report.id, event.currentTarget), text: "Copy report as Markdown" }),
        h("a", { class: "button button--quiet", href: `/api/audits/${report.id}`, download: `pane-${hostOf(report.url)}.json`, text: "Download JSON" }),
      ),
    ),
    h("p", { class: "scores__caption", text:
      `Scores from Pane’s fixed checks on the server HTML of ${report.pages.length} page${report.pages.length === 1 ? "" : "s"}. ` +
      "Google’s Lighthouse score for the same area is shown beside each one: the two measure different things and can differ in either direction. " +
      "A finding that rests only on Lighthouse evidence does not lower Pane’s score, so read the number together with the findings count." }),
    h("div", { class: "scores" }, ...report.scores.map(scoreBlock)),
  );
}

const GOALS = { enquiries: "Enquiries", sales: "Sales", signups: "Sign-ups", bookings: "Bookings", donations: "Donations", information: "Informing readers", other: "Other" };

/** What the audit assumed the business is for. Priorities rest on this, so it is shown before them. */
function businessBlock(business) {
  if (!business) {
    return h("div", { class: "business" },
      h("p", { class: "business__label", text: "What this site is for" }),
      h("p", { class: "business__note", text: "The AI could not work this out, so impact below is explained in general terms. Re-run with the goal filled in to rank findings against it." }));
  }
  const stated = business.source === "stated";
  return h("div", { class: "business" },
    h("p", { class: "business__label", text: stated ? "What this site is for, as you stated" : "What this site is for, as the AI read it" }),
    stated && h("p", { class: "business__goal", text: `“${business.stated_goal}”` }),
    h("p", { class: stated ? "business__reading" : "business__goal", text: stated ? `How the AI read that against the site: ${business.goal_statement}` : business.goal_statement }),
    h("dl", { class: "business__facts" },
      h("dt", { text: "Business" }), h("dd", { text: business.business_type }),
      h("dt", { text: "Audience" }), h("dd", { text: business.audience }),
      h("dt", { text: "Main goal" }), h("dd", { text: GOALS[business.primary_goal] ?? business.primary_goal })),
    h("p", { class: "business__note", text: stated
      ? "Findings and priorities below are judged against this goal."
      : `Inferred from the pages (confidence ${Math.round(business.confidence * 100)}%), not confirmed by anyone. Findings and priorities below are judged against it; if it is wrong, re-run with the goal filled in.` }),
    business.supporting_quotes.length > 0 && h("details", {},
      h("summary", { text: `What on the site says so (${business.supporting_quotes.length})` }),
      ...business.supporting_quotes.map((quote) => h("blockquote", { text: `“${quote}”` }))),
  );
}

function scoreBlock(score) {
  const name = DIMENSIONS[score.dimension];
  const scored = score.score != null;
  return h("div", { class: "score" },
    h("h3", { class: "score__name", text: name }),
    scored
      ? h("p", { class: "score__value" }, String(score.score), h("small", { text: " / 100" }))
      : h("p", { class: "score__value score__value--none", text: "Not scored" }),
    scored && h("div", { class: "score__bar", role: "img", "aria-label": `${name}, Pane’s HTML checks: ${score.score} out of 100` },
      h("i", { style: `inline-size:${score.score}%` })),
    h("p", { class: "score__counts", text: scored
      ? `Pane’s HTML checks: ${score.passed} pass · ${score.warned} warn · ${score.failed} fail`
      : "Judged by the AI specialist from the page text; no automated score." }),
    score.lighthouse != null && h("p", { class: "score__other" },
      h("span", { class: "mono", text: `${score.lighthouse} / 100` }), " Google Lighthouse, first page"),
    h("p", { class: "score__other" }, score.findings
      ? [h("span", { class: `tag tag--${score.worst_severity}`, text: `${score.findings} finding${score.findings === 1 ? "" : "s"}` }), ` below, most serious: ${score.worst_severity}`]
      : "No findings in this area"),
    score.summary && h("p", { class: "score__summary", text: score.summary }),
  );
}

const LIGHTHOUSE_CATEGORIES = { performance: "Performance", accessibility: "Accessibility", "best-practices": "Best practices", seo: "SEO" };
const BAND = { pass: "good", warn: "needs work", fail: "poor", info: "" };

function pagespeedPanel(pagespeed) {
  const title = "Google PageSpeed Insights";
  if (!pagespeed) {
    return panel("pagespeed", title, null,
      h("p", { class: "empty", text: "No PageSpeed data in this audit. The reason is listed under “What this audit did not look at”." }));
  }
  // One row per metric, with the lab and the real-user reading side by side.
  const rows = new Map();
  for (const metric of pagespeed.metrics) {
    if (!rows.has(metric.label)) rows.set(metric.label, {});
    rows.get(metric.label)[metric.source] = metric;
  }
  const reading = (label, metric) => h("td", { "data-label": label },
    metric ? [h("span", { class: "mono", text: metric.display }), " ", h("span", { class: `tag tag--${metric.status}`, text: BAND[metric.status] })] : "no data");
  const band = (score) => (score >= 90 ? "pass" : score >= 50 ? "warn" : "fail");
  return panel("pagespeed", title,
    `Google loaded ${hostOf(pagespeed.url)} once on an emulated mid-range phone (Lighthouse ${pagespeed.lighthouse_version ?? ""}). ` +
    "Lab numbers move a little between runs. Real-user numbers appear only when Chrome has enough visits on record.",
    h("div", { class: "scores scores--compact" }, ...Object.entries(LIGHTHOUSE_CATEGORIES)
      .filter(([key]) => pagespeed.categories[key] != null)
      .map(([key, name]) => h("div", { class: "score" },
        h("h3", { class: "score__name", text: name }),
        h("p", { class: "score__value" }, String(pagespeed.categories[key]), h("small", { text: " / 100" })),
        h("p", { class: "score__counts" }, h("span", { class: `tag tag--${band(pagespeed.categories[key])}`, text: BAND[band(pagespeed.categories[key])] }))))),
    h("table", { class: "data data--spaced" },
      h("thead", {}, h("tr", {}, h("th", { text: "Metric" }), h("th", { text: "Lab, this run" }), h("th", { text: "Real users, 75th percentile, 28 days" }))),
      h("tbody", {}, ...[...rows].map(([label, sources]) => h("tr", {},
        h("td", { "data-label": "Metric", text: label }), reading("Lab", sources.lab), reading("Real users", sources.field))))),
    h("div", { class: "summary__actions" },
      h("a", { class: "button button--quiet", href: pagespeed.report_url, target: "_blank", rel: "noopener noreferrer", text: "Open the full report on pagespeed.web.dev" })),
  );
}

function tags(finding, quickWins) {
  return h("p", { class: "tagline" },
    h("span", { class: `tag tag--${finding.severity}`, text: finding.severity }),
    h("span", { class: "fact", text: DIMENSIONS[finding.dimension] }),
    h("span", { class: "fact", text: `${finding.effort} effort` }),
    h("span", { class: "fact", title: BASIS[finding.basis], text: finding.basis }),
    quickWins.has(finding.id) && h("span", { class: "fact", text: "quick win" }),
  );
}

function prioritiesPanel(report, findingById, quickWins) {
  const items = report.synthesis.priorities.filter((priority) => findingById.has(priority.finding_id));
  return panel("fix-first", "Fix first", "Ordered by harm to visitors and the business, then by how cheap the fix is.",
    items.length
      ? h("ol", { class: "priorities" }, ...items.map((priority) => {
          const finding = findingById.get(priority.finding_id);
          return h("li", { class: "priority" },
            h("div", {},
              h("p", { class: "priority__title" }, h("a", { href: `#finding-${finding.id}`, text: finding.title })),
              tags(finding, quickWins),
              h("p", { class: "priority__why", text: priority.rationale }),
            ),
          );
        }))
      : h("p", { class: "empty", text: "Nothing to prioritise: no finding survived verification against the evidence." }),
  );
}

function findingsPanel(report, evidenceById, quickWins) {
  const list = h("div", { id: "finding-list" });
  const counts = {};
  for (const finding of report.findings) counts[finding.dimension] = (counts[finding.dimension] ?? 0) + 1;
  const show = (dimension) => {
    const shown = report.findings.filter((finding) => !dimension || finding.dimension === dimension);
    list.replaceChildren(...(shown.length
      ? shown.map((finding) => findingCard(finding, evidenceById, quickWins))
      : [h("p", { class: "empty", text: "No findings in this dimension. Its checks are listed under Evidence." })]));
  };
  const filters = h("div", { class: "filters", role: "group", "aria-label": "Filter findings by dimension" });
  const options = [[null, `All ${report.findings.length}`],
    ...Object.entries(DIMENSIONS).map(([key, name]) => [key, `${name} ${counts[key] ?? 0}`])];
  for (const [key, label] of options) {
    filters.append(h("button", { class: "filter", type: "button", "aria-pressed": String(key === null), text: label,
      onclick: (event) => {
        for (const button of filters.children) button.setAttribute("aria-pressed", String(button === event.currentTarget));
        show(key);
      } }));
  }
  show(null);
  return panel("findings", "Findings", "Each one cites the observations it rests on. Open “Evidence” to check it yourself.", filters, list);
}

function findingCard(finding, evidenceById, quickWins) {
  const cited = finding.evidence_ids.map((id) => evidenceById.get(id)).filter(Boolean);
  return h("article", { class: "finding", id: `finding-${finding.id}` },
    h("div", {},
      h("h3", {}, h("span", { class: "finding__id", text: finding.id }), finding.title),
      tags(finding, quickWins),
    ),
    h("dl", { class: "finding__body" },
      h("dt", { text: "What was seen" }), h("dd", { text: finding.observation }),
      h("dt", { text: "Why it matters" }), h("dd", { text: finding.impact }),
      h("dt", { text: "What to change" }), h("dd", { text: finding.recommendation }),
      h("dt", { text: "How to check it" }), h("dd", { text: finding.verification }),
    ),
    finding.quote && h("blockquote", { class: "finding__quote" }, `“${finding.quote}”`,
      h("footer", { text: "Quoted by the AI and confirmed to be on the site." })),
    h("details", {},
      h("summary", { text: `Evidence (${cited.length})` }),
      h("div", { class: "evidence-list" }, ...cited.map(evidenceBlock)),
    ),
  );
}

function evidenceBlock(item) {
  return h("div", { class: "evidence-item" },
    h("p", { class: "evidence-item__head" },
      h("span", { class: `tag tag--${item.status}`, text: item.status }),
      h("span", { class: "mono", text: item.id }),
      h("a", { href: safeHref(item.page_url), rel: "noopener noreferrer", target: "_blank", text: item.page_url }),
    ),
    h("p", { text: item.summary }),
    item.snippet && h("pre", { text: item.snippet }),
  );
}

function evidencePanel(report) {
  const rows = report.evidence.map((item) =>
    h("tr", {},
      h("td", { "data-label": "Status" }, h("span", { class: `tag tag--${item.status}`, text: item.status })),
      h("td", { "data-label": "Check", class: "mono", text: item.id }),
      h("td", { "data-label": "Observed", text: item.summary }),
    ));
  return panel("evidence", "Evidence",
    "Everything the fixed checks recorded, including what passed. This is the only material the AI was allowed to cite.",
    h("details", {},
      h("summary", { text: `Show all ${report.evidence.length} observations` }),
      h("table", { class: "data" },
        h("thead", {}, h("tr", {}, h("th", { text: "Status" }), h("th", { text: "Check" }), h("th", { text: "Observed" }))),
        h("tbody", {}, ...rows)),
    ),
  );
}

function runPanel(report) {
  const total = (key) => report.telemetry.reduce((sum, row) => sum + row[key], 0);
  const cell = (label, text, numeric) => h("td", { "data-label": label, class: numeric ? "num" : null, text });
  const rows = report.telemetry.map((row) =>
    h("tr", {},
      cell("Agent", row.agent),
      cell("Model", row.model),
      h("td", { "data-label": "Status" }, h("span", { class: `tag tag--${row.status === "ok" ? "pass" : row.status === "failed" ? "fail" : "info"}`, text: row.status })),
      cell("Time", seconds(row.duration_ms), true),
      cell("Tokens in", row.input_tokens.toLocaleString(), true),
      cell("Tokens out", row.output_tokens.toLocaleString(), true),
      cell("Sent back", String(row.grounding_retries), true),
    ));
  return panel("run-details", "Run details",
    "What each agent cost, and how often its answer was sent back for citing evidence that does not exist.",
    h("table", { class: "data" },
      h("thead", {}, h("tr", {},
        h("th", { text: "Agent" }), h("th", { text: "Model" }), h("th", { text: "Status" }), h("th", { class: "num", text: "Time" }),
        h("th", { class: "num", text: "Tokens in" }), h("th", { class: "num", text: "Tokens out" }), h("th", { class: "num", text: "Sent back" }))),
      h("tbody", {}, ...rows),
      h("tfoot", {}, h("tr", {},
        cell("Total", "Whole audit"), cell(null, ""), cell(null, ""),
        cell("Time", seconds(report.duration_ms), true),
        cell("Tokens in", total("input_tokens").toLocaleString(), true),
        cell("Tokens out", total("output_tokens").toLocaleString(), true),
        cell("Sent back", String(total("grounding_retries")), true)))),
    h("h3", { class: "subhead", text: "What this audit did not look at" }),
    h("ul", { class: "limits" }, ...report.limitations.map((note) => h("li", { text: note }))),
  );
}

async function copyMarkdown(auditId, button) {
  const original = button.textContent;
  try {
    const response = await fetch(`/api/audits/${auditId}/report.md`);
    if (!response.ok) throw new Error(String(response.status));
    await navigator.clipboard.writeText(await response.text());
    button.textContent = "Copied to clipboard";
  } catch {
    button.textContent = "Copy failed. Use Download JSON instead";
  }
  setTimeout(() => (button.textContent = original), 2400);
}

// ---------------------------------------------------------------- recent audits

async function loadRecent() {
  try {
    const audits = await (await fetch("/api/audits")).json();
    if (!audits.length) return;
    $("recent-list").replaceChildren(...audits.map((audit) =>
      h("li", {},
        h("a", { href: `?audit=${audit.id}`, text: hostOf(audit.url) }),
        h("span", { text: ` ${audit.findings} findings · ${new Date(audit.created_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}` }))));
    $("recent").hidden = false;
  } catch {
    // The list is a convenience; the page works without it.
  }
}

// ---------------------------------------------------------------- boot

paintBackdrop("");
$("audit-form").addEventListener("submit", startAudit);
$("url").addEventListener("input", (event) => paintBackdrop(hostOf(event.target.value.trim())));
loadRecent();

const requested = new URLSearchParams(location.search).get("audit");
if (requested) loadReport(requested);
