"""The business-context step: what the site is for, and whether every later agent is told."""

from dataclasses import replace

from fastapi.testclient import TestClient
from pydantic_ai.models.function import FunctionModel

from tests.conftest import ORIGIN, _answer, profiler_stub
from web_auditor.agents import profile_prompt, run_profiler, specialist_prompt, synthesis_prompt
from web_auditor.api import create_app
from web_auditor.models import AuditJob, AuditRequest, BusinessProfile, Goal
from web_auditor.report_md import to_markdown
from web_auditor.service import AuditService

PROFILE = BusinessProfile(business_type="Coffee roastery", audience="Home brewers", primary_goal=Goal.SIGNUPS,
                          goal_statement="Start a coffee subscription.", confidence=0.8)  # fmt: skip


async def run(service: AuditService, **request) -> AuditJob:
    job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=1, **request))
    async for _ in service.events(job.id):
        pass
    return job


async def test_profile_is_inferred_and_its_quotes_are_on_the_site(home_page, settings):
    profile, telemetry = await run_profiler([home_page.facts], None, FunctionModel(profiler_stub), settings)
    assert profile.source == "inferred" and profile.stated_goal is None
    assert profile.supporting_quotes and all(quote in home_page.facts.text for quote in profile.supporting_quotes)
    assert telemetry.agent == "business-profiler" and telemetry.status == "ok" and telemetry.grounding_retries == 0


async def test_a_stated_goal_wins_and_is_marked_as_stated(home_page, settings):
    goal = "Get cafes to order wholesale beans"
    profile, _ = await run_profiler([home_page.facts], goal, FunctionModel(profiler_stub), settings)
    assert profile.source == "stated" and profile.stated_goal == goal and profile.goal_statement == goal
    assert f"<stated_goal>{goal}</stated_goal>" in profile_prompt([home_page.facts], goal)
    assert "<stated_goal>" not in profile_prompt([home_page.facts], None)


async def test_invented_quotes_are_rejected_and_the_profile_is_dropped(home_page, settings):
    def invents(messages, info):
        return _answer(info, {"business_type": "Bank", "audience": "Everyone", "primary_goal": "sales",
                              "goal_statement": "Open an account.", "supporting_quotes": ["Trusted since 1850"],
                              "confidence": 0.9})  # fmt: skip

    profile, telemetry = await run_profiler([home_page.facts], None, FunctionModel(invents), settings)
    assert profile is None and telemetry.status == "failed"
    assert telemetry.grounding_retries == settings.agent_retries + 1


def test_every_downstream_agent_is_given_the_business_context(home_page):
    with_context = specialist_prompt([], PROFILE)
    assert with_context.startswith("<business_context>") and '"primary_goal":"signups"' in with_context
    assert '"confidence"' not in with_context  # only what an agent needs to reason about impact
    assert "<business_context>" not in specialist_prompt([])
    assert '"goal_statement": "Start a coffee subscription."' in synthesis_prompt([], [], PROFILE)
    assert '"business"' not in synthesis_prompt([], [])


async def test_report_carries_the_profile_and_says_it_was_inferred(settings, stub_models, site_transport):
    report = (await run(AuditService(settings, stub_models, site_transport))).report
    assert report.business.business_type == "Stub coffee roastery" and report.business.source == "inferred"
    assert any("inferred by AI" in note for note in report.limitations)
    assert "**What this site is for (inferred by AI from the site):**" in to_markdown(report)


async def test_stated_goal_flows_from_the_request_to_the_report(settings, stub_models, site_transport):
    job = await run(AuditService(settings, stub_models, site_transport), goal="  Sell gift subscriptions  ")
    assert job.goal == "Sell gift subscriptions"
    assert job.report.business.source == "stated" and job.report.business.goal_statement == "Sell gift subscriptions"
    assert not any("inferred by AI" in note for note in job.report.limitations)
    assert "“Sell gift subscriptions”" in to_markdown(job.report)  # the goal appears in the user's own words


async def test_audit_survives_a_failed_profiler(settings, stub_models, site_transport):
    def invents(messages, info):
        return _answer(info, {"business_type": "x", "audience": "y", "primary_goal": "other", "goal_statement": "z",
                              "supporting_quotes": ["not on the page at all"], "confidence": 0.1})  # fmt: skip

    models = replace(stub_models, profiler=FunctionModel(invents))
    report = (await run(AuditService(settings, models, site_transport))).report
    assert report.business is None and report.findings
    assert report.telemetry[0].agent == "business-profiler" and report.telemetry[0].status == "failed"
    assert any("could not be profiled" in note for note in report.limitations)


def test_goal_is_accepted_and_bounded_by_the_api(settings, stub_models, site_transport):
    with TestClient(create_app(settings, AuditService(settings, stub_models, site_transport))) as client:
        assert client.post("/api/audits", json={"url": f"{ORIGIN}/", "goal": "x" * 301}).status_code == 422
        audit_id = client.post("/api/audits", json={"url": f"{ORIGIN}/", "max_pages": 1,
                                                    "goal": "Book a tasting"}).json()["id"]  # fmt: skip
        client.get(f"/api/audits/{audit_id}/events")
        job = client.get(f"/api/audits/{audit_id}").json()
        assert job["goal"] == "Book a tasting" and job["report"]["business"]["source"] == "stated"
        assert client.get(f"/api/audits/{audit_id}/report.pdf").content.startswith(b"%PDF")
