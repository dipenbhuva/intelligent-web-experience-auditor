"""Render a report as Markdown, for pasting into a ticket or a pull request."""

from web_auditor.models import AuditReport, DimensionScore, Finding


def to_markdown(report: AuditReport) -> str:
    findings = {f.id: f for f in report.findings}  # id -> finding: O(1) lookups below
    evidence = {e.id: e for e in report.evidence}
    lines = [
        f"# Web audit: {report.url}",
        "",
        f"_{report.created_at:%Y-%m-%d %H:%M} UTC · {len(report.pages)} page(s) · "
        f"{len(report.findings)} verified finding(s)_",
        "",
        *_business(report),
        report.synthesis.executive_summary,
        "",
        "## Scores (automated checks, not AI)",
        "",
        "| Dimension | Pane's HTML checks | Pass | Warn | Fail | Lighthouse (first page) | Findings |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {s.dimension.value} | {'n/a' if s.score is None else s.score} | {s.passed} | {s.warned} | {s.failed} "
        f"| {'n/a' if s.lighthouse is None else s.lighthouse} | {_found(s)} |"
        for s in report.scores
    ]

    lines += ["", "## Fix first", ""]
    prioritized = [p for p in report.synthesis.priorities if p.finding_id in findings]
    if not prioritized:
        lines.append("Nothing prioritised.")
    for rank, priority in enumerate(prioritized, start=1):
        lines.append(f"{rank}. **{findings[priority.finding_id].title}** ({priority.finding_id}): {priority.rationale}")

    lines += ["", "## Findings", ""]
    for finding in report.findings:
        lines += _finding(finding, evidence)

    lines += ["## Limitations", ""] + [f"- {note}" for note in report.limitations]
    return "\n".join(lines) + "\n"


def _found(score: DimensionScore) -> str:
    return f"{score.findings}, worst {score.worst_severity.value}" if score.worst_severity else "0"


def _business(report: AuditReport) -> list[str]:
    business = report.business
    if business is None:
        return []
    origin = "stated by the person who ran the audit" if business.source == "stated" else "inferred by AI from the site"
    goal = business.goal_statement
    if business.source == "stated" and business.stated_goal:
        goal = f"“{business.stated_goal}” As read against the site: {business.goal_statement}"
    return [
        f"**What this site is for ({origin}):** {goal}",
        "",
        f"- Business: {business.business_type}",
        f"- Audience: {business.audience}",
        f"- Main goal: {business.primary_goal.value}",
        "",
    ]


def _finding(finding: Finding, evidence: dict) -> list[str]:
    lines = [
        f"### {finding.id} · {finding.title}",
        "",
        f"{finding.dimension.value} · severity **{finding.severity.value}** · effort {finding.effort.value} · "
        f"{finding.basis.value} · confidence {finding.confidence:.0%}",
        "",
        f"**Observed:** {finding.observation}",
        "",
        f"**Why it matters:** {finding.impact}",
        "",
        f"**Do this:** {finding.recommendation}",
        "",
        f"**How to check it worked:** {finding.verification}",
        "",
        "**Evidence:**",
    ]
    for evidence_id in finding.evidence_ids:
        item = evidence.get(evidence_id)
        if item:
            lines.append(f"- `{item.id}` ({item.page_url}): {item.summary}")
    lines.append("")
    return lines
