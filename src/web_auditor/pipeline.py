"""The audit as a LangGraph state graph.

             ┌─> pagespeed ─┐
    crawl ───┤              ├─> inspect -> [seo | accessibility | performance | content] -> synthesize
             └─> profile ───┘               (four Pydantic AI agents, run in parallel)

`profile` is an agent that works out what the business is and what its site is for, so the
specialists and the lead can judge problems against that goal instead of in the abstract. It and
PageSpeed both start only once the crawl has succeeded, and run side by side.

LangGraph owns *orchestration* (order, fan-out/fan-in, streaming progress). Pydantic AI owns each
*agent* (prompt, structured output, retries). To add a specialist: add a Dimension, give it a
FOCUS prompt in agents.py and tag some checks with it — the graph picks it up from the enum.
"""

import asyncio
import logging
import operator
import uuid
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Annotated, Any, TypedDict

import httpx
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from web_auditor import observability as obs
from web_auditor.agents import ModelRegistry, run_profiler, run_specialist, run_synthesizer
from web_auditor.checks import Page, run_checks, score_dimensions
from web_auditor.config import Settings
from web_auditor.extractor import extract_facts
from web_auditor.fetcher import AuditError, SiteFetcher, normalize_url, pick_internal_pages
from web_auditor.grounding import GroundingContext
from web_auditor.models import (
    AgentTelemetry,
    AuditReport,
    BusinessProfile,
    Dimension,
    DimensionScore,
    Evidence,
    Finding,
    PageSpeedSummary,
    PageSummary,
    Severity,
    SpecialistResult,
)
from web_auditor.pagespeed import PageSpeedUnavailable, fetch_pagespeed, parse_pagespeed

logger = logging.getLogger(__name__)

WITHOUT_PAGESPEED = (
    "The audit reads the HTML and headers the server returns. JavaScript is not executed, so content "
    "rendered client-side, colour contrast, layout and Core Web Vitals are not assessed."
)
WITH_PAGESPEED = (
    "Checks with ids starting p1, p2… read the HTML and headers the server returns, without running "
    "JavaScript. Rendered behaviour (Core Web Vitals, colour contrast) comes only from Google PageSpeed "
    "Insights, which measured the first page once on an emulated mid-range phone; other pages were not "
    "measured that way, and lab numbers vary from run to run."
)
STANDING_LIMITATIONS = (
    "The response time under Evidence is one request from the machine running this tool.",
    "Scores are a weighted pass rate of the automated checks listed under Evidence. They are not "
    "produced by the AI and are not comparable to Lighthouse scores.",
)


class AuditState(TypedDict, total=False):
    audit_id: str
    url: str
    goal: str | None  # what the person running the audit says the site is for, if they said
    max_pages: int
    business: BusinessProfile | None
    pages: list[Page]
    pagespeed: PageSpeedSummary | None
    pagespeed_evidence: list[Evidence]
    evidence: list[Evidence]
    scores: list[DimensionScore]
    grounding: GroundingContext  # built once, shared read-only by the four specialists
    # Written by parallel branches, so these two need a reducer that merges instead of overwrites.
    specialist_results: Annotated[list[SpecialistResult], operator.add]
    agent_telemetry: Annotated[list[AgentTelemetry], operator.add]  # agents that are not specialists
    limitations: Annotated[list[str], operator.add]
    report: AuditReport


Node = Callable[[AuditState], Awaitable[dict[str, Any]]]


def stage(name: str, describe: Callable[[dict[str, Any]], str | None] = lambda update: None):
    """Wrap a graph node with a trace span, a duration metric, a log line and progress events."""

    def decorate(node: Node) -> Node:
        @wraps(node)
        async def wrapper(state: AuditState) -> dict[str, Any]:
            emit = get_stream_writer()
            emit({"stage": name, "state": "started"})
            with obs.timed_span("stage {stage}", stage=name) as elapsed_ms:
                try:
                    update = await node(state)
                except Exception as exc:
                    emit(
                        {"stage": name, "state": "failed", "detail": str(exc) if isinstance(exc, AuditError) else None}
                    )
                    raise
                duration = elapsed_ms()
            obs.stage_duration.record(duration, {"stage": name})
            detail = describe(update)
            logger.info("stage finished", extra={"stage": name, "duration_ms": duration, "detail": detail})
            emit({"stage": name, "state": "finished", "detail": detail})
            return update

        return wrapper

    return decorate


def build_graph(settings: Settings, models: ModelRegistry, transport: httpx.AsyncBaseTransport | None = None):
    """Compile the audit graph. `transport` lets tests serve fixture pages without a network."""

    @stage("crawl", lambda u: f"{len(u['pages'])} page(s) fetched")
    async def crawl(state: AuditState) -> dict[str, Any]:
        url = normalize_url(state["url"])
        notes: list[str] = []
        async with SiteFetcher(settings, transport) as fetcher:
            policy = await fetcher.robots(url)
            if policy.note:
                notes.append(policy.note)
            if not policy.allows(url):
                raise AuditError(f"robots.txt disallows fetching {url} for this tool, so it was not audited.")

            home = await _load(fetcher, url)
            # Usually stops after a few links, but a page whose links are mostly disallowed or duplicates
            # costs links x robots rules, so it does not run on the event loop either.
            extra_urls = await asyncio.to_thread(
                pick_internal_pages, home.facts.links, home.snapshot.url, policy, state["max_pages"] - 1
            )
            extra = await asyncio.gather(*(_load(fetcher, u) for u in extra_urls), return_exceptions=True)

        pages = [home]
        for extra_url, result in zip(extra_urls, extra, strict=True):
            if isinstance(result, Page):
                pages.append(result)
            elif isinstance(result, AuditError):
                notes.append(f"Skipped {extra_url}: {result}")
            else:
                raise result
        if any(page.snapshot.truncated for page in pages):
            notes.append(f"At least one page exceeded {settings.max_html_bytes // 1000} KB and was truncated.")
        notes.append(f"{len(pages)} page(s) were audited; the rest of the site was not visited.")
        return {"pages": pages, "limitations": notes}

    def describe_profile(update: dict[str, Any]) -> str:
        business: BusinessProfile | None = update["business"]
        return "Not available" if business is None else f"{business.business_type}; goal: {business.primary_goal.value}"

    @stage("profile", describe_profile)
    async def profile(state: AuditState) -> dict[str, Any]:
        facts = [page.facts for page in state["pages"]]
        business, telemetry = await run_profiler(facts, state.get("goal"), models.profiler, settings)
        notes = []
        if business is None:
            notes.append("The business could not be profiled, so impact is explained in general terms "
                         "rather than against this site's goal.")  # fmt: skip
        elif business.source == "inferred":
            notes.append(
                "What the business is and what its site is for was inferred by AI from the pages, not confirmed "
                "by anyone. Priorities rest on that reading; state the goal in the form to set it yourself."
            )
        return {"business": business, "agent_telemetry": [telemetry], "limitations": notes}

    def describe_pagespeed(update: dict[str, Any]) -> str:
        summary: PageSpeedSummary | None = update["pagespeed"]
        if summary is None:
            return "Not available" if settings.pagespeed_enabled else "Turned off"
        return f"Lighthouse performance {summary.categories.get('performance', '?')}/100"

    @stage("pagespeed", describe_pagespeed)
    async def pagespeed(state: AuditState) -> dict[str, Any]:
        """Optional by design: any failure becomes a note, never a failed audit."""
        if not settings.pagespeed_enabled:
            return {"pagespeed": None, "pagespeed_evidence": []}
        url = normalize_url(state["url"])
        try:
            payload = await fetch_pagespeed(url, settings, transport)
            summary, evidence = parse_pagespeed(payload, url)
        except PageSpeedUnavailable as exc:
            logger.warning("pagespeed unavailable: %s", exc)
            note = f"Google PageSpeed Insights data is missing from this audit: {exc}."
            return {"pagespeed": None, "pagespeed_evidence": [], "limitations": [note]}
        except (KeyError, TypeError, ValueError):
            logger.exception("pagespeed response could not be read")
            note = "Google PageSpeed Insights answered in a shape this tool could not read, so it was left out."
            return {"pagespeed": None, "pagespeed_evidence": [], "limitations": [note]}
        return {"pagespeed": summary, "pagespeed_evidence": evidence}

    @stage("inspect", lambda u: f"{len(u['evidence'])} observations recorded")
    async def inspect(state: AuditState) -> dict[str, Any]:
        # Linear in the size of the pages (up to max_pages x max_html_bytes), so off the event loop like parsing.
        return await asyncio.to_thread(_inspect, state["pages"], state.get("pagespeed_evidence", []))

    def specialist_node(dimension: Dimension) -> Node:
        def describe(update: dict[str, Any]) -> str:
            result: SpecialistResult = update["specialist_results"][0]
            if result.telemetry.status != "ok":
                return result.telemetry.status
            return f"{len(result.drafts)} finding(s)"

        @stage(dimension.value, describe)
        async def run(state: AuditState) -> dict[str, Any]:
            result = await run_specialist(
                dimension,
                state["evidence"],
                state["grounding"],
                models.specialists[dimension],
                settings,
                state.get("business"),
            )
            notes = []
            if result.telemetry.status == "failed":
                notes.append(f"The {dimension.value} specialist did not complete ({result.telemetry.error}); "
                             "its checks are still listed under Evidence.")  # fmt: skip
            return {"specialist_results": [result], "limitations": notes}

        return run

    @stage("synthesize", lambda u: f"{len(u['report'].findings)} verified finding(s)")
    async def synthesize(state: AuditState) -> dict[str, Any]:
        # Parallel branches finish in any order; sort so finding ids are stable from run to run.
        order = {dimension: index for index, dimension in enumerate(Dimension)}
        results = sorted(state["specialist_results"], key=lambda r: order[r.dimension])
        summaries = {r.dimension: r.summary for r in results}

        findings: list[Finding] = []
        for result in results:
            for draft in result.drafts:
                findings.append(Finding(id=f"F{len(findings) + 1}", dimension=result.dimension, **draft.model_dump()))
                obs.findings_total.add(1, {"dimension": result.dimension.value, "severity": draft.severity.value})

        scores = _scores_in_context(state["scores"], summaries, findings, state.get("pagespeed"))
        synthesis, synth_telemetry = await run_synthesizer(
            findings, scores, models.synthesizer, settings, state.get("business")
        )

        report = AuditReport(
            id=state["audit_id"],
            url=state["pages"][0].snapshot.url,
            pages=[
                PageSummary(
                    url=p.snapshot.url,
                    status_code=p.snapshot.status_code,
                    title=p.facts.title,
                    elapsed_ms=p.snapshot.elapsed_ms,
                    html_bytes=p.snapshot.html_bytes,
                    word_count=p.facts.word_count,
                )
                for p in state["pages"]
            ],  # fmt: skip
            business=state.get("business"),
            scores=scores,
            pagespeed=state.get("pagespeed"),
            evidence=state["evidence"],
            findings=findings,
            synthesis=synthesis,
            telemetry=[*state.get("agent_telemetry", []), *(r.telemetry for r in results), synth_telemetry],
            limitations=[
                *state.get("limitations", []),
                WITH_PAGESPEED if state.get("pagespeed") else WITHOUT_PAGESPEED,
                *STANDING_LIMITATIONS,
            ],
        )
        return {"report": report}

    graph = StateGraph(AuditState)
    graph.add_node("crawl", crawl)
    graph.add_node("pagespeed", pagespeed)
    graph.add_node("profile", profile)
    graph.add_node("inspect", inspect)
    graph.add_node("synthesize", synthesize)
    graph.add_edge(START, "crawl")
    # Both wait for the crawl: nothing is sent to Google or a model for a URL robots.txt refused.
    # They then overlap, so the ~20-40 s PageSpeed run hides the profiler's few seconds.
    graph.add_edge("crawl", "pagespeed")
    graph.add_edge("crawl", "profile")
    graph.add_edge(["pagespeed", "profile"], "inspect")
    for dimension in Dimension:
        graph.add_node(dimension.value, specialist_node(dimension))
        graph.add_edge("inspect", dimension.value)
    graph.add_edge([dimension.value for dimension in Dimension], "synthesize")
    graph.add_edge("synthesize", END)
    return graph.compile()


_SEVERITY_ORDER = (Severity.CRITICAL, Severity.HIGH, Severity.MEDIUM, Severity.LOW)


def _scores_in_context(
    scores: list[DimensionScore],
    summaries: dict[Dimension, str | None],
    findings: list[Finding],
    pagespeed: PageSpeedSummary | None,
) -> list[DimensionScore]:
    """Put what a reader needs next to each score: Google's number for the same area and what was found.

    Pane's score counts only its own HTML checks. A dimension can read 100 while Lighthouse measured a
    problem and a finding reports it, so the three are always shown together. One pass over the findings.
    """
    by_dimension: dict[Dimension, list[Severity]] = {dimension: [] for dimension in Dimension}
    for finding in findings:
        by_dimension[finding.dimension].append(finding.severity)
    lighthouse = pagespeed.categories if pagespeed else {}
    return [
        score.model_copy(
            update={
                "summary": summaries.get(score.dimension),
                "lighthouse": lighthouse.get(score.dimension.value),  # Lighthouse has no "content" category
                "findings": len(by_dimension[score.dimension]),
                "worst_severity": min(by_dimension[score.dimension], key=_SEVERITY_ORDER.index, default=None),
            }
        )
        for score in scores
    ]


def _inspect(pages: list[Page], pagespeed_evidence: list[Evidence]) -> dict[str, Any]:
    evidence = run_checks(pages) + pagespeed_evidence
    grounding = GroundingContext.build(evidence, [page.facts for page in pages])
    return {"evidence": evidence, "scores": score_dimensions(evidence), "grounding": grounding}


async def _load(fetcher: SiteFetcher, url: str) -> Page:
    snapshot = await fetcher.page(url)
    # HTML parsing is CPU-bound; keep it off the event loop so other audits and SSE streams stay live.
    facts = await asyncio.to_thread(extract_facts, snapshot)
    return Page(snapshot=snapshot, facts=facts)


def new_audit_id() -> str:
    return uuid.uuid4().hex[:12]
