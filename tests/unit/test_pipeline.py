from dataclasses import replace

import httpx
from pydantic_ai.models.function import FunctionModel

from tests.conftest import ORIGIN, PAGE_HEADERS, always_hallucinating, site_handler
from web_auditor.models import AuditJob, AuditRequest, Dimension
from web_auditor.service import AuditService


async def run(service: AuditService, url: str = f"{ORIGIN}/", max_pages: int = 2) -> AuditJob:
    job = service.start(AuditRequest(url=url, max_pages=max_pages))
    async for _ in service.events(job.id):
        pass
    return job


async def test_audit_runs_end_to_end(settings, stub_models, site_transport):
    job = await run(AuditService(settings, stub_models, site_transport))
    report = job.report
    assert job.status == "done" and report is not None
    assert [page.url for page in report.pages] == [f"{ORIGIN}/", f"{ORIGIN}/about"]
    assert [finding.id for finding in report.findings] == [f"F{n}" for n in range(1, len(report.findings) + 1)]
    assert [t.agent for t in report.telemetry] == [
        "business-profiler", *(f"{d.value}-specialist" for d in Dimension), "synthesizer"]  # fmt: skip
    assert report.duration_ms > 0


async def test_each_score_is_shown_with_lighthouse_and_its_findings(settings, stub_models, site_transport):
    report = (await run(AuditService(settings, stub_models, site_transport))).report
    scores = {score.dimension: score for score in report.scores}
    # Google's number for the same area sits beside Pane's own, so neither is read alone.
    assert (scores[Dimension.PERFORMANCE].score, scores[Dimension.PERFORMANCE].lighthouse) == (76, 46)
    assert scores[Dimension.ACCESSIBILITY].lighthouse == 81 and scores[Dimension.SEO].lighthouse == 92
    assert scores[Dimension.CONTENT].lighthouse is None  # Lighthouse has no content category
    for dimension, score in scores.items():
        own = [finding for finding in report.findings if finding.dimension is dimension]
        assert score.findings == len(own)
        assert (score.worst_severity is None) == (not own)


async def test_every_finding_is_backed_by_real_evidence(settings, stub_models, site_transport):
    report = (await run(AuditService(settings, stub_models, site_transport))).report
    evidence_ids = {item.id for item in report.evidence}
    finding_ids = {finding.id for finding in report.findings}
    assert report.findings
    assert all(set(finding.evidence_ids) <= evidence_ids for finding in report.findings)
    assert all(priority.finding_id in finding_ids for priority in report.synthesis.priorities)


async def test_progress_events_cover_every_stage_in_order(settings, stub_models, site_transport):
    job = await run(AuditService(settings, stub_models, site_transport))
    finished = [event.stage for event in job.events if event.state == "finished"]
    assert finished[0] == "crawl" and finished[-1] == "synthesize"
    assert set(finished[1:3]) == {"pagespeed", "profile"}  # these two run side by side after the crawl
    assert finished[3] == "inspect"
    assert set(finished[4:-1]) == {d.value for d in Dimension}
    started = [event.stage for event in job.events if event.state == "started"]
    assert sorted(started) == sorted(finished)


async def test_one_failing_specialist_degrades_the_report_instead_of_failing_it(settings, stub_models, site_transport):
    specialists = {**stub_models.specialists, Dimension.SEO: FunctionModel(always_hallucinating)}
    service = AuditService(settings, replace(stub_models, specialists=specialists), site_transport)
    report = (await run(service)).report
    seo = next(t for t in report.telemetry if t.agent == "seo-specialist")
    assert seo.status == "failed"
    assert not [f for f in report.findings if f.dimension is Dimension.SEO]
    assert [f for f in report.findings if f.dimension is Dimension.ACCESSIBILITY]
    assert any("seo specialist did not complete" in note for note in report.limitations)
    assert any(item.dimension is Dimension.SEO for item in report.evidence)  # the checks are still reported


async def test_robots_disallow_stops_the_audit_with_a_clear_message(settings, stub_models, site_transport):
    job = await run(AuditService(settings, stub_models, site_transport), url=f"{ORIGIN}/private/staff")
    assert job.status == "failed" and "robots.txt disallows" in job.error and job.report is None
    # Nothing is sent to Google or a model for a URL the site asked us not to fetch.
    assert {event.stage for event in job.events} == {"crawl"}
    assert any(event.stage == "crawl" and event.state == "failed" for event in job.events)


async def test_unexpected_errors_are_not_leaked_to_the_user(settings, stub_models):
    def explode(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        raise RuntimeError("secret internal detail")

    job = await run(AuditService(settings, stub_models, httpx.MockTransport(explode)))
    assert job.status == "failed" and "secret" not in job.error


async def test_an_extra_page_that_fails_is_skipped_and_noted(settings, stub_models):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/":
            return httpx.Response(200, headers=PAGE_HEADERS, text='<html lang="en"><a href="/gone">Gone</a></html>')
        return httpx.Response(404)

    report = (await run(AuditService(settings, stub_models, httpx.MockTransport(handler)))).report
    assert len(report.pages) == 1
    assert any(note.startswith(f"Skipped {ORIGIN}/gone") for note in report.limitations)


async def test_reports_are_persisted_and_reloaded(settings, stub_models, site_transport):
    job = await run(AuditService(settings, stub_models, site_transport))
    fresh = AuditService(settings, stub_models, site_transport)  # a restarted server
    assert fresh.get(job.id).report == job.report
    assert [item["id"] for item in fresh.recent()] == [job.id]


async def test_recent_skips_unreadable_reports_instead_of_showing_fewer(settings, stub_models, site_transport):
    service = AuditService(settings, stub_models, site_transport)
    job = await run(service, max_pages=1)
    (settings.report_dir / "ffffffffffff.json").write_text("{not json")
    (settings.report_dir / "notes.json").write_text("{}")
    assert [item["id"] for item in service.recent(limit=1)] == [job.id]


async def test_pagespeed_evidence_is_merged_and_summarised(settings, stub_models, site_transport):
    report = (await run(AuditService(settings, stub_models, site_transport))).report
    assert report.pagespeed.categories == {"performance": 46, "accessibility": 81, "best-practices": 96, "seo": 92}
    ids = {item.id for item in report.evidence}
    assert {"psi.perf.lcp", "psi.perf.field-cls", "psi.a11y.color-contrast", "psi.seo.meta-description"} <= ids
    assert any("PageSpeed" in note and "first page" in note for note in report.limitations)
    # Lighthouse items are citable but do not move our own scores.
    assert all(item.weight == 0 for item in report.evidence if item.id.startswith("psi."))


async def test_pagespeed_failure_is_a_note_not_a_failed_audit(settings, stub_models):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "www.googleapis.com":
            return httpx.Response(429, json={"error": {"code": 429}})
        return site_handler(request)

    report = (await run(AuditService(settings, stub_models, httpx.MockTransport(handler)))).report
    assert report.pagespeed is None and report.findings
    assert not any(item.id.startswith("psi.") for item in report.evidence)
    assert any("quota" in note and "PAGESPEED_API_KEY" in note for note in report.limitations)
    assert any("Core Web Vitals are not assessed" in note for note in report.limitations)


async def test_pagespeed_can_be_turned_off(settings, stub_models):
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host != "www.googleapis.com", "PageSpeed was called although it is disabled"
        return site_handler(request)

    off = settings.model_copy(update={"pagespeed_enabled": False})
    job = await run(AuditService(off, stub_models, httpx.MockTransport(handler)))
    assert job.status == "done" and job.report.pagespeed is None
    assert next(e.detail for e in job.events if e.stage == "pagespeed" and e.state == "finished") == "Turned off"


def test_report_ids_from_the_url_cannot_escape_the_report_directory(settings, stub_models, site_transport):
    service = AuditService(settings, stub_models, site_transport)
    assert service.get("../../etc/passwd") is None
    assert service.get("not-an-id") is None
