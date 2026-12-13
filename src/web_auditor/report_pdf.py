"""Render a whole report as a PDF: summary, scores, PageSpeed, priorities, every finding with its
evidence, the full list of observations, run details and limitations.

Pure Python (fpdf2), so there is no browser or system library to install. The DejaVu fonts are
bundled because report text comes from arbitrary websites and the PDF core fonts only cover Latin-1.
Characters the bundled fonts still lack (emoji, CJK) are replaced with "?" rather than failing.
"""

from pathlib import Path
from urllib.parse import urlsplit

from fpdf import FPDF
from fpdf.enums import WrapMode
from fpdf.fonts import FontFace

from web_auditor.models import AuditReport, Evidence, Finding, Status

FONT_DIR = Path(__file__).parent / "fonts"
MARGIN = 18
SNIPPET_CHARS = 420

INK = (7, 33, 26)
MUTED = (62, 88, 80)
ACCENT = (0, 86, 66)
RULE = (196, 216, 208)
WELL = (236, 245, 241)
TONE = {  # status / severity -> colour; always printed next to the word itself
    "critical": (158, 20, 30),
    "high": (143, 59, 0),
    "medium": (105, 78, 0),
    "low": MUTED,
    Status.FAIL: (158, 20, 30),
    Status.WARN: (143, 59, 0),
    Status.PASS: ACCENT,
    Status.INFO: MUTED,
}
DIMENSION_NAMES = {
    "seo": "Search visibility",
    "accessibility": "Accessibility",
    "performance": "Performance",
    "content": "Content",
}
LIGHTHOUSE_NAMES = {
    "performance": "Performance",
    "accessibility": "Accessibility",
    "best-practices": "Best practices",
    "seo": "SEO",
}


def to_pdf(report: AuditReport) -> bytes:
    pdf = _ReportPdf(report)
    pdf.cover()
    pdf.scores()
    pdf.pagespeed()
    pdf.priorities()
    pdf.findings()
    pdf.observations()
    pdf.run_details()
    return bytes(pdf.output())


class _ReportPdf(FPDF):
    def __init__(self, report: AuditReport) -> None:
        super().__init__(format="A4", unit="mm")
        self.report = report
        self.host = urlsplit(report.url).hostname or report.url
        self.evidence = {item.id: item for item in report.evidence}  # id -> evidence: O(1) per citation
        self.set_margins(MARGIN, MARGIN, MARGIN)
        self.set_auto_page_break(True, margin=MARGIN)
        self.add_font("sans", "", FONT_DIR / "DejaVuSans.ttf")
        self.add_font("sans", "B", FONT_DIR / "DejaVuSans-Bold.ttf")
        self.add_font("mono", "", FONT_DIR / "DejaVuSansMono.ttf")
        self._glyphs = {family: self.fonts[key].cmap for family, key in (("sans", "sans"), ("mono", "mono"))}
        self.set_title(f"Web audit: {self.host}")
        self.set_author("Pane web experience auditor")
        self.set_creation_date(report.created_at)
        self.add_page()

    # ---- primitives ----------------------------------------------------------

    def footer(self) -> None:
        self.set_y(-12)
        self._font("sans", 7.5, MUTED)
        self.cell(0, 5, self._safe(f"Pane web audit · {self.host} · {self.report.created_at:%Y-%m-%d}"))
        self.cell(0, 5, f"{self.page_no()} / {{nb}}", align="R")

    def _font(self, family: str, size: float, color: tuple[int, int, int] = INK, bold: bool = False) -> None:
        self.set_font(family, "B" if bold else "", size)
        self.set_text_color(*color)

    def _safe(self, text: str, family: str = "sans") -> str:
        glyphs = self._glyphs[family]
        return "".join(ch if ord(ch) in glyphs or ch in "\n\t" else "?" for ch in text).replace("\t", "  ")

    def _text(self, text: str, size: float = 9.5, color=INK, bold: bool = False, family: str = "sans",
              line: float | None = None, wrap: WrapMode = WrapMode.WORD, fill: bool = False) -> None:  # fmt: skip
        self._font(family, size, color, bold)
        self.set_x(self.l_margin)
        self.multi_cell(0, line or size * 0.5, self._safe(text, family), align="L", wrapmode=wrap, fill=fill,
                        new_x="LMARGIN", new_y="NEXT", padding=(1.5, 2.5) if fill else 0)  # fmt: skip

    def _heading(self, text: str, note: str | None = None) -> None:
        if self.will_page_break(34):  # never leave a section title alone at the foot of a page
            self.add_page()
        self.ln(7)
        self._text(text, 15, INK, bold=True, line=7)
        self.set_draw_color(*RULE)
        self.line(self.l_margin, self.get_y() + 1, self.w - self.r_margin, self.get_y() + 1)
        self.ln(3)
        if note:
            self._text(note, 8.5, MUTED)
            self.ln(2)

    def _labelled(self, label: str, text: str) -> None:
        self._text(label, 8, MUTED, bold=True)
        self._text(text, 9.5)
        self.ln(1.5)

    def _table(self, widths: tuple[float, ...], header: tuple[str, ...], rows: list[tuple[str, ...]]) -> None:
        self._font("sans", 8.5)
        self.set_draw_color(*RULE)
        self.set_fill_color(255, 255, 255)  # a quote block earlier may have left the tinted fill active
        heading_style = FontFace(emphasis="BOLD", color=MUTED)
        with self.table(col_widths=widths, borders_layout="HORIZONTAL_LINES", line_height=5, text_align="LEFT",
                        headings_style=heading_style, padding=(1, 1.5)) as table:  # fmt: skip
            for cells in (header, *rows):
                row = table.row()
                for cell in cells:
                    row.cell(self._safe(cell))
        self.ln(2)

    # ---- sections ------------------------------------------------------------

    def cover(self) -> None:
        report = self.report
        self._text("WEB EXPERIENCE AUDIT", 8, ACCENT, bold=True)
        self.ln(1)
        self._text(self.host, 24, INK, bold=True, family="sans", line=11, wrap=WrapMode.CHAR)
        self.ln(1)
        self._text(
            f"{report.url}  ·  {len(report.pages)} page(s) read  ·  {len(report.evidence)} observations  ·  "
            f"{len(report.findings)} verified findings  ·  {report.created_at:%Y-%m-%d %H:%M} UTC",
            8.5, MUTED, wrap=WrapMode.CHAR,
        )  # fmt: skip
        self.ln(4)
        self._business()
        self._text(report.synthesis.executive_summary, 11, line=6)
        self.ln(1.5)
        source = ("Written by code: the AI summary step did not complete." if report.synthesis.source == "fallback"
                  else "Summary written by AI from the verified findings in this document.")  # fmt: skip
        self._text(source, 8, MUTED)

    def _business(self) -> None:
        business = self.report.business
        if business is None:
            return
        stated = business.source == "stated"
        label = "WHAT THIS SITE IS FOR, AS STATED" if stated else "WHAT THIS SITE IS FOR, AS THE AI READ IT"
        self._text(label, 8, MUTED, bold=True)
        if stated and business.stated_goal:
            self._text(f"“{business.stated_goal}”", 11, bold=True, line=6)
            self._text(f"How the AI read that against the site: {business.goal_statement}", 9)
        else:
            self._text(business.goal_statement, 11, bold=True, line=6)
        self.ln(0.5)
        self._text(f"Business: {business.business_type}", 9)
        self._text(f"Audience: {business.audience}", 9)
        self._text(f"Main goal: {business.primary_goal.value}", 9)
        note = ("Findings and priorities are judged against this goal." if stated else
                f"Inferred from the pages (confidence {business.confidence:.0%}), not confirmed by anyone. Findings "
                "and priorities are judged against it.")  # fmt: skip
        self._text(note, 8, MUTED)
        for quote in business.supporting_quotes:
            self._text(f"“{quote}”", 7.5, MUTED, family="mono", wrap=WrapMode.CHAR)
        self.ln(4)

    def scores(self) -> None:
        self._heading(
            "Scores from Pane's checks",
            f"Weighted pass rate of fixed checks on the server HTML of {len(self.report.pages)} page(s). Not produced "
            "by AI. Google's Lighthouse score for the same area is beside each one: the two measure different things "
            "and can differ in either direction. Findings that rest only on Lighthouse evidence do not lower Pane's "
            "score.",
        )
        rows = [
            (
                DIMENSION_NAMES[s.dimension],
                "Not scored"
                if s.score is None
                else f"{s.score} / 100\n{s.passed} pass · {s.warned} warn · {s.failed} fail",
                "n/a" if s.lighthouse is None else f"{s.lighthouse} / 100",
                f"{s.findings}, worst {s.worst_severity.value}" if s.worst_severity else "0",
                s.summary or "",
            )
            for s in self.report.scores
        ]
        header = ("Dimension", "Pane's HTML checks", "Lighthouse, first page", "Findings", "Specialist's summary (AI)")
        self._table((28, 34, 22, 22, 68), header, rows)

    def pagespeed(self) -> None:
        data = self.report.pagespeed
        if data is None:
            self._heading("Google PageSpeed Insights")
            self._text("No PageSpeed data in this audit. The reason is listed under limitations.", 9.5, MUTED)
            return
        self._heading(
            "Google PageSpeed Insights",
            f"Google loaded {data.url} once on an emulated mid-range phone (Lighthouse "
            f"{data.lighthouse_version or 'version unknown'}). Lab numbers vary between runs. Real-user numbers "
            "appear only when Chrome has enough visits on record.",
        )
        self._table(
            (43.5, 43.5, 43.5, 43.5),
            tuple(LIGHTHOUSE_NAMES[key] for key in LIGHTHOUSE_NAMES if key in data.categories),
            [tuple(f"{data.categories[key]} / 100" for key in LIGHTHOUSE_NAMES if key in data.categories)],
        )
        readings: dict[str, dict[str, str]] = {}
        for metric in data.metrics:
            readings.setdefault(metric.label, {})[metric.source] = f"{metric.display} ({_BAND[metric.status]})"
        rows = [(label, by.get("lab", "no data"), by.get("field", "no data")) for label, by in readings.items()]
        self._table((64, 50, 60), ("Metric", "Lab, this run", "Real users, 75th percentile, 28 days"), rows)
        self._font("sans", 8.5, ACCENT)
        self.cell(
            0, 5, "Open the full report on pagespeed.web.dev", link=data.report_url, new_x="LMARGIN", new_y="NEXT"
        )

    def priorities(self) -> None:
        self._heading("Fix first", "Ordered by harm to visitors and the business, then by how cheap the fix is.")
        findings = {finding.id: finding for finding in self.report.findings}
        ranked = [p for p in self.report.synthesis.priorities if p.finding_id in findings]
        if not ranked:
            self._text("Nothing to prioritise: no finding survived verification against the evidence.", 9.5, MUTED)
        quick_wins = set(self.report.synthesis.quick_wins)
        for rank, priority in enumerate(ranked, start=1):
            finding = findings[priority.finding_id]
            self._text(f"{rank}.  {finding.title}", 10.5, bold=True, line=5.5)
            self._tagline(finding, finding.id in quick_wins)
            self._text(priority.rationale, 9.5, MUTED)
            self.ln(3)

    def findings(self) -> None:
        self._heading("Findings", "Each finding cites the observations it rests on; they are printed under it.")
        quick_wins = set(self.report.synthesis.quick_wins)
        for finding in self.report.findings:
            if self.will_page_break(40):
                self.add_page()
            self._text(f"{finding.id}  {finding.title}", 11.5, bold=True, line=6)
            self._tagline(finding, finding.id in quick_wins)
            self.ln(1.5)
            self._labelled("WHAT WAS SEEN", finding.observation)
            self._labelled("WHY IT MATTERS", finding.impact)
            self._labelled("WHAT TO CHANGE", finding.recommendation)
            self._labelled("HOW TO CHECK IT WORKED", finding.verification)
            if finding.quote:
                self.set_fill_color(*WELL)
                self._text(f"“{finding.quote}”", 8.5, family="mono", fill=True, wrap=WrapMode.CHAR)
                self._text("Quoted by the AI and confirmed to be on the site.", 7.5, MUTED)
                self.ln(1.5)
            if self.will_page_break(18):  # keep the label with its first item
                self.add_page()
            self._text("EVIDENCE", 8, MUTED, bold=True)
            for evidence_id in finding.evidence_ids:
                if item := self.evidence.get(evidence_id):
                    self._evidence(item, with_snippet=True)
            self.ln(5)

    def observations(self) -> None:
        self._heading(
            "All observations",
            "Everything the fixed checks and PageSpeed recorded, including what passed. This is the only material "
            "the AI was allowed to cite.",
        )
        for item in self.report.evidence:
            self._evidence(item, with_snippet=False)

    def run_details(self) -> None:
        report = self.report
        self._heading("Run details", "What each agent cost, and how often its answer was sent back for citing "
                      "evidence that does not exist.")  # fmt: skip
        rows = [
            (t.agent, t.model, t.status, f"{t.duration_ms / 1000:.1f} s", f"{t.input_tokens:,}", f"{t.output_tokens:,}",
             str(t.grounding_retries))
            for t in report.telemetry
        ]  # fmt: skip
        rows.append((
            "Whole audit", "", "", f"{report.duration_ms / 1000:.1f} s",
            f"{sum(t.input_tokens for t in report.telemetry):,}", f"{sum(t.output_tokens for t in report.telemetry):,}",
            str(sum(t.grounding_retries for t in report.telemetry)),
        ))  # fmt: skip
        header = ("Agent", "Model", "Status", "Time", "Tokens in", "Tokens out", "Sent back")
        self._table((40, 50, 16, 16, 19, 19, 14), header, rows)
        self.ln(2)
        self._text("What this audit did not look at", 10.5, bold=True, line=5.5)
        self.ln(1)
        for note in report.limitations:
            self._text(f"•  {note}", 9, MUTED)
            self.ln(1)

    # ---- pieces ---------------------------------------------------------------

    def _tagline(self, finding: Finding, quick_win: bool) -> None:
        self._font("sans", 8, TONE[finding.severity.value], bold=True)
        self.set_x(self.l_margin)
        self.write(4.5, finding.severity.value.upper())
        self._font("sans", 8, MUTED)
        facts = [DIMENSION_NAMES[finding.dimension], f"{finding.effort.value} effort", finding.basis.value,
                 f"confidence {finding.confidence:.0%}"]  # fmt: skip
        if quick_win:
            facts.append("quick win")
        self.write(4.5, self._safe("   ·   " + "   ·   ".join(facts)))
        self.ln(5.5)

    def _evidence(self, item: Evidence, with_snippet: bool) -> None:
        if self.will_page_break(14):
            self.add_page()
        self._font("sans", 7.5, TONE[item.status], bold=True)
        self.set_x(self.l_margin)
        self.write(4.2, item.status.value.upper())
        self._font("mono", 7.5, MUTED)
        self.write(
            4.2, self._safe(f"   {item.id}   {item.page_url}", "mono"), link=item.page_url if with_snippet else ""
        )
        self.ln(4.6)
        self._text(item.summary, 9)
        if with_snippet and item.snippet:
            snippet = item.snippet if len(item.snippet) <= SNIPPET_CHARS else item.snippet[: SNIPPET_CHARS - 1] + "…"
            self.set_fill_color(*WELL)
            self._text(snippet, 7.5, family="mono", fill=True, wrap=WrapMode.CHAR, line=3.8)
        self.ln(2)


_BAND = {Status.PASS: "good", Status.WARN: "needs work", Status.FAIL: "poor", Status.INFO: "unrated"}
