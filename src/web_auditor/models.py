"""Pydantic models for every piece of data that crosses a boundary.

Three groups:
- what was *observed* on the site (PageSnapshot, PageFacts, Evidence) — produced by plain code;
- what the *AI* says about it (FindingDraft, SpecialistOutput, SynthesisOutput) — validated LLM output;
- what the app returns (AuditReport and friends).
"""

from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Dimension(StrEnum):
    SEO = "seo"
    ACCESSIBILITY = "accessibility"
    PERFORMANCE = "performance"
    CONTENT = "content"


class Status(StrEnum):
    PASS = "pass"
    WARN = "warn"
    FAIL = "fail"
    INFO = "info"  # an observation with no pass/fail meaning; not scored


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Effort(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class Basis(StrEnum):
    OBSERVED = "observed"
    INFERRED = "inferred"


# --------------------------------------------------------------------------- observed


class PageSnapshot(BaseModel):
    """One fetched page, exactly as the server returned it."""

    model_config = ConfigDict(frozen=True)

    requested_url: str
    url: str  # after redirects
    status_code: int
    elapsed_ms: float
    html: str = Field(repr=False)
    html_bytes: int
    truncated: bool = False
    headers: dict[str, str] = Field(default_factory=dict)


class Heading(BaseModel):
    level: int
    text: str


class Image(BaseModel):
    src: str
    alt: str | None  # None = attribute missing; "" = explicitly decorative
    has_dimensions: bool
    lazy: bool
    snippet: str


class Link(BaseModel):
    href: str
    text: str
    internal: bool


class Script(BaseModel):
    src: str | None
    in_head: bool
    blocking: bool  # external, in <head>, no async/defer/module
    third_party: bool
    inline_bytes: int = 0


class FormField(BaseModel):
    kind: str
    name: str
    labelled: bool
    snippet: str


class PageFacts(BaseModel):
    """Everything the extractor pulled out of one page's HTML. No judgement yet."""

    url: str
    lang: str | None = None
    title: str | None = None
    meta_description: str | None = None
    canonical: str | None = None
    robots_meta: str | None = None
    viewport: str | None = None
    open_graph: dict[str, str] = Field(default_factory=dict)
    json_ld_types: list[str] = Field(default_factory=list)
    headings: list[Heading] = Field(default_factory=list)
    images: list[Image] = Field(default_factory=list)
    links: list[Link] = Field(default_factory=list)
    scripts: list[Script] = Field(default_factory=list)
    stylesheets: int = 0
    inline_style_bytes: int = 0
    fields: list[FormField] = Field(default_factory=list)
    unnamed_controls: list[str] = Field(default_factory=list)  # source excerpts
    text: str = Field("", repr=False)
    word_count: int = 0


class Evidence(BaseModel):
    """One observed fact about one page. Findings must cite these by id."""

    id: str
    dimension: Dimension
    check: str
    status: Status
    page_url: str
    summary: str
    snippet: str | None = None  # excerpt of the page source or response headers
    data: dict[str, Any] = Field(default_factory=dict)
    weight: int = 1


class PageSpeedMetric(BaseModel):
    id: str
    label: str
    display: str
    status: Status
    source: Literal["lab", "field"]  # lab = one Lighthouse run; field = real Chrome users over 28 days


class PageSpeedSummary(BaseModel):
    """The headline numbers from Google PageSpeed Insights for the first page, for display."""

    url: str
    strategy: str
    lighthouse_version: str | None = None
    fetched_at: str | None = None
    categories: dict[str, int] = Field(default_factory=dict)  # Lighthouse category -> 0-100
    metrics: list[PageSpeedMetric] = Field(default_factory=list)
    field_overall: str | None = None  # FAST / AVERAGE / SLOW, when Google has real-user data
    report_url: str


# --------------------------------------------------------------------------- AI output


class FindingDraft(BaseModel):
    """A single issue or opportunity, as returned by a specialist agent."""

    title: str = Field(max_length=140, description="Short, specific name of the issue. No hype.")
    severity: Severity = Field(description="How much this hurts users or the business if left alone.")
    basis: Basis = Field(
        description="'observed' if the evidence directly shows the problem; "
        "'inferred' if you are reasoning beyond what the evidence literally shows."
    )
    evidence_ids: list[str] = Field(
        min_length=1, description="Ids of the evidence items that support this finding. Only ids you were given."
    )
    quote: str | None = Field(
        None,
        description="Optional. Text copied character-for-character from the page text or an evidence snippet. "
        "Leave null rather than paraphrase.",
    )
    observation: str = Field(description="What the evidence shows, stated factually.")
    impact: str = Field(description="Why it matters to visitors or the business. Do not invent numbers.")
    recommendation: str = Field(description="The concrete change to make, specific enough to act on.")
    verification: str = Field(
        description="How to confirm the fix worked, in one or two sentences: what to look at afterwards, and which "
        "cited evidence id should change (for example 'p1.seo.h1 should report exactly one <h1>')."
    )
    effort: Effort = Field(description="Rough implementation effort for a web team.")
    confidence: float = Field(ge=0, le=1, description="Your confidence that this is a real, worthwhile issue.")


class Goal(StrEnum):
    ENQUIRIES = "enquiries"  # get in touch, request a quote, book a call
    SALES = "sales"  # buy something on the site
    SIGNUPS = "signups"  # create an account, start a trial, subscribe
    BOOKINGS = "bookings"  # reserve a slot, table, room or appointment
    DONATIONS = "donations"
    INFORMATION = "information"  # inform or publish; no transaction
    OTHER = "other"


class BusinessProfileOutput(BaseModel):
    """What kind of business this is and what its site is for, as returned by the profiling agent."""

    business_type: str = Field(max_length=120, description="What the organisation is, in plain words. No hype.")
    audience: str = Field(max_length=200, description="Who the site is trying to reach, as far as the pages say.")
    primary_goal: Goal = Field(description="The one thing the site most needs a visitor to do.")
    goal_statement: str = Field(
        max_length=240, description="One sentence: what a successful visit looks like for this business."
    )
    supporting_quotes: list[str] = Field(
        default_factory=list,
        max_length=3,
        description="Up to three short passages copied character-for-character from the site that show this. "
        "Leave empty rather than paraphrase.",
    )
    confidence: float = Field(ge=0, le=1, description="How sure you are, given how much the pages actually say.")


class BusinessProfile(BusinessProfileOutput):
    # "stated" = the person running the audit told us the goal; "inferred" = the AI read it off the site.
    source: Literal["stated", "inferred"] = "inferred"
    stated_goal: str | None = None


class SpecialistOutput(BaseModel):
    summary: str = Field(description="Two or three sentences on the state of this dimension.")
    findings: list[FindingDraft] = Field(max_length=6, description="Most important first. Fewer, better findings.")


class Finding(FindingDraft):
    """A draft that passed grounding, with its identity in the report."""

    id: str
    dimension: Dimension


class Priority(BaseModel):
    finding_id: str = Field(description="Id of an existing finding, e.g. 'F3'.")
    rationale: str = Field(description="One sentence: why this comes at this position.")


class SynthesisOutput(BaseModel):
    executive_summary: str = Field(description="Three or four plain sentences for a non-specialist stakeholder.")
    priorities: list[Priority] = Field(max_length=5, description="What to fix first, in order.")
    quick_wins: list[str] = Field(
        default_factory=list, max_length=5, description="Finding ids that are low effort and worth doing now."
    )


class Synthesis(SynthesisOutput):
    source: Literal["ai", "fallback"] = "ai"  # "fallback" = ranked by code because the model call failed


# --------------------------------------------------------------------------- report


class AgentTelemetry(BaseModel):
    agent: str
    model: str
    status: Literal["ok", "failed", "skipped"]
    duration_ms: float = 0
    requests: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    grounding_retries: int = 0
    error: str | None = None


class SpecialistResult(BaseModel):
    dimension: Dimension
    summary: str | None = None
    drafts: list[FindingDraft] = Field(default_factory=list)
    telemetry: AgentTelemetry


class DimensionScore(BaseModel):
    dimension: Dimension
    score: int | None  # 0-100 from deterministic checks; None when nothing was scorable
    passed: int = 0
    warned: int = 0
    failed: int = 0
    summary: str | None = None  # the specialist's words; the number is not the model's
    # Shown beside `score` so a reader never sees one number without its context.
    lighthouse: int | None = None  # Google's score for the same area, first page only, when PageSpeed ran
    findings: int = 0  # verified findings in this dimension
    worst_severity: Severity | None = None  # of those findings


class PageSummary(BaseModel):
    url: str
    status_code: int
    title: str | None
    elapsed_ms: float
    html_bytes: int
    word_count: int


class AuditReport(BaseModel):
    id: str
    url: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    duration_ms: float = 0
    pages: list[PageSummary]
    business: BusinessProfile | None = None
    scores: list[DimensionScore]
    pagespeed: PageSpeedSummary | None = None
    evidence: list[Evidence]
    findings: list[Finding]
    synthesis: Synthesis
    telemetry: list[AgentTelemetry]
    limitations: list[str]


# --------------------------------------------------------------------------- API


class AuditRequest(BaseModel):
    url: str = Field(min_length=4, max_length=2000)
    max_pages: int | None = Field(None, ge=1, le=5)
    goal: str | None = Field(None, max_length=300)  # optional: what the site is meant to achieve


class ProgressEvent(BaseModel):
    stage: str
    state: Literal["started", "finished", "failed"]
    detail: str | None = None
    at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class AuditJob(BaseModel):
    id: str
    url: str
    goal: str | None = None
    status: Literal["running", "done", "failed"] = "running"
    events: list[ProgressEvent] = Field(default_factory=list)
    report: AuditReport | None = None
    error: str | None = None
