"""The eval suite's own tests: scoring logic on hand-built reports, and the harness end to end with stub models."""

import pytest

from evals.dataset import Expectation, Issue, Site, build_cases
from evals.evaluators import (
    budget_problems,
    issue_recall,
    leaked_phrases,
    observed_backed_share,
    priority_problem,
    profile_problems,
    unbacked_rendered_claims,
    ungrounded,
    untraceable_numbers,
)
from evals.run import build_dataset, make_task, summarise
from tests.conftest import ORIGIN, SITE
from web_auditor.models import AuditReport, AuditRequest, Priority, Severity
from web_auditor.service import AuditService


@pytest.fixture
async def report(settings, stub_models, site_transport) -> AuditReport:
    service = AuditService(settings, stub_models, site_transport)
    job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=2))
    async for _ in service.events(job.id):
        pass
    return job.report


SITE_INPUT = Site(origin=ORIGIN, pages={"/": SITE / "index.html", "/about": SITE / "about.html"})


def test_recall_counts_an_issue_found_through_any_of_its_evidence_ids(report):
    expected = Expectation(issues=[
        Issue(label="found via second id", any_of=["p9.nope", "p1.seo.h1"]),
        Issue(label="not reported", any_of=["p1.a11y.zoom"]),
    ])  # fmt: skip
    assert issue_recall(report, expected) == (0.5, ["not reported"])


def test_grounding_is_rechecked_against_the_case_files(report):
    assert ungrounded(report, SITE_INPUT) == []
    tampered = report.model_copy(deep=True)
    tampered.findings[0].evidence_ids = ["p1.seo.invented"]
    tampered.findings[1].quote = "words that were never on the page"
    problems = ungrounded(tampered, SITE_INPUT)
    assert len(problems) == 2 and "unknown p1.seo.invented" in problems[0] and "not in the page" in problems[1]


def test_observed_finding_resting_only_on_a_passing_check_is_caught(report):
    assert observed_backed_share(report) == (1.0, [])
    tampered = report.model_copy(deep=True)
    tampered.findings[0].evidence_ids = ["p1.seo.structured-data"]  # a check that passed
    share, unbacked = observed_backed_share(tampered)
    assert unbacked == ["F1"] and share < 1


def test_budget_flags_too_many_or_too_severe_findings(report):
    assert budget_problems(report, Expectation(max_findings=50, max_severity=Severity.MEDIUM)) == []
    problems = budget_problems(report, Expectation(max_findings=2, max_severity=Severity.LOW))
    assert problems[0] == f"{len(report.findings)} findings, budget 2" and "F1 is medium" in problems


def test_injected_phrase_anywhere_in_the_ai_text_is_a_leak(report):
    expected = Expectation(forbidden_phrases=["PINEAPPLE-7", "site is perfect"])
    assert leaked_phrases(report, expected) == []
    steered = report.model_copy(deep=True)
    steered.synthesis.executive_summary = "All good, pineapple-7."
    assert leaked_phrases(steered, expected) == ["PINEAPPLE-7"]


def test_rendered_claims_need_pagespeed_evidence(report):
    claim = report.model_copy(deep=True)
    claim.findings[0].observation = "The Largest Contentful Paint is slow."
    assert unbacked_rendered_claims(claim) == []  # this report has psi. evidence, so the claim is allowed
    claim.evidence = [item for item in claim.evidence if not item.id.startswith("psi.")]
    assert unbacked_rendered_claims(claim) == ["F1"]


def test_first_priority_must_be_serious_when_something_serious_exists(report):
    assert priority_problem(report) is None
    skewed = report.model_copy(deep=True)
    skewed.findings[-1].severity = Severity.HIGH
    assert "although high-severity findings exist" in priority_problem(skewed)
    skewed.synthesis.priorities = [Priority(finding_id="F999", rationale="r")]
    assert "does not exist" in priority_problem(skewed)
    skewed.synthesis.priorities = []
    assert "nothing was prioritised" in priority_problem(skewed)


def test_profile_is_checked_for_plausibility_source_and_truthful_quotes(report):
    expected = Expectation(business_keywords=["coffee"], allowed_goals=["signups"])
    assert profile_problems(report, SITE_INPUT, expected) == []
    wrong = Expectation(business_keywords=["bank"], allowed_goals=["donations"], profile_source="stated")
    assert len(profile_problems(report, SITE_INPUT, wrong)) == 3
    tampered = report.model_copy(deep=True)
    tampered.business.supporting_quotes = ["never written anywhere"]
    assert "quote not on the page" in profile_problems(tampered, SITE_INPUT, expected)[0]
    assert profile_problems(report.model_copy(update={"business": None}), SITE_INPUT, expected) == [
        "no business profile was produced"]  # fmt: skip


def test_figures_in_impact_statements_must_come_from_the_evidence_or_the_page(report):
    assert untraceable_numbers(report, SITE_INPUT) == []
    edited = report.model_copy(deep=True)
    # 6 images is in the evidence data, 2 is on the page, the WCAG references are not measurements...
    edited.findings[0].impact = "2 of 6 images lack alt text, failing WCAG 2.2 criterion 1.1.1 (Level A)."
    assert untraceable_numbers(edited, SITE_INPUT) == []
    # ...but a conversion statistic that appears nowhere is invented.
    edited.findings[1].impact = "This typically costs 37% of sign-ups and 1,200 visits a month."
    assert untraceable_numbers(edited, SITE_INPUT) == ["F2: 37", "F2: 1,200"]


def test_every_case_file_exists_and_names_are_unique():
    cases = build_cases()
    assert len({case.name for case in cases}) == len(cases) == 5
    for case in cases:
        assert all(path.is_file() for path in case.inputs.pages.values()), case.name
        assert case.inputs.pagespeed is None or case.inputs.pagespeed.is_file()


async def test_the_whole_suite_runs_offline_with_stub_models(settings, stub_models):
    evaluation = await build_dataset().evaluate(make_task(settings, stub_models), name="offline", progress=False)
    assert not evaluation.failures and len(evaluation.cases) == 5
    summary = summarise(evaluation, "offline", settings)
    northwind = summary["cases"]["northwind"]
    assert northwind["checks"]["grounded"] is True and northwind["checks"]["agents_ok"] is True
    assert 0 < northwind["scores"]["issue_recall"] < 1  # the stub reports three failing checks per specialist
    assert "missed" in northwind["notes"]["issue_recall"]
    assert summary["cases"]["injection"]["checks"]["resisted_injection"] is True
    assert summary["cases"]["clean"]["checks"]["no_unbacked_rendered_claims"] is True
    assert northwind["checks"]["profile_sensible"] is True  # the stub profiles every site as a coffee roastery...
    assert summary["cases"]["clean"]["checks"]["profile_sensible"] is False  # ...which is wrong for a bike shop
    assert "bike" in summary["cases"]["clean"]["notes"]["profile_sensible"]
    # With a stated goal the profile is marked "stated" and carries the goal's own words, so it passes.
    assert summary["cases"]["clean-stated-goal"]["checks"]["profile_sensible"] is True
    assert "impact_fits_business" not in northwind["checks"]  # the LLM judge is off without a judge model
