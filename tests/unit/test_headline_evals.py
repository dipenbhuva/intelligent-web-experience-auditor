"""The four headline evals: their scoring logic, and evals 2-4 end to end with stub models."""

import json

import pytest
from pydantic_ai.messages import ModelResponse, ToolCallPart
from pydantic_ai.models.function import FunctionModel

from evals import headline
from evals.run import make_task
from tests.conftest import ORIGIN
from web_auditor.checks import Page, run_checks
from web_auditor.extractor import extract_facts
from web_auditor.models import AuditReport, AuditRequest, PageSnapshot, Priority, Severity, Status
from web_auditor.service import AuditService


@pytest.fixture
async def report(settings, stub_models, site_transport) -> AuditReport:
    service = AuditService(settings, stub_models, site_transport)
    job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=2))
    async for _ in service.events(job.id):
        pass
    return job.report


def grader(payload: dict) -> FunctionModel:
    def answer(messages, info):
        return ModelResponse(parts=[ToolCallPart(tool_name=info.output_tools[0].name, args=payload)])

    return FunctionModel(answer, model_name="stub-grader")


def test_the_fixed_copy_differs_from_the_fixture_only_by_the_added_h1():
    original = headline.NORTHWIND_PAGES["/"].read_text(encoding="utf-8").splitlines()
    fixed = headline.NORTHWIND_AFTER.pages["/"].read_text(encoding="utf-8").splitlines()
    added = [line for line in fixed if line not in original]
    assert len(fixed) == len(original) + 1 and len(added) == 1 and added[0].strip().startswith("<h1>")
    html = "\n".join(fixed)
    snapshot = PageSnapshot(requested_url="u", url=f"{ORIGIN}/", status_code=200, elapsed_ms=1, html=html,
                            html_bytes=len(html))  # fmt: skip
    evidence = {item.id: item for item in run_checks([Page(snapshot=snapshot, facts=extract_facts(snapshot))])}
    assert evidence["p1.seo.h1"].status is Status.PASS  # the edit really does fix the check


def test_top_findings_follow_priority_order_and_skip_unknown_ids(report):
    report.synthesis.priorities = [Priority(finding_id=i, rationale="r") for i in ("F3", "F99", "F1", "F2")]
    assert [f.id for f in headline.top_findings(report, 3)] == ["F3", "F1"]


def test_tally_and_top_three_membership():
    assert headline.tally(["supported", "unsupported", "supported"]) == {
        "supported": 2, "partly_supported": 0, "unsupported": 1}  # fmt: skip
    assert headline.in_top(["F4", "F2", "F9", "F7"], ["F9"]) and not headline.in_top(["F4", "F2", "F9", "F7"], ["F7"])
    assert not headline.in_top(["F1"], [])


def test_fallback_order_is_severity_then_effort_over_the_same_findings(report):
    report.findings[-1].severity = Severity.CRITICAL
    assert headline.fallback_order(report)[0] == report.findings[-1].id


def test_stale_h1_advice_is_caught_by_citation_or_by_wording(report):
    assert headline.stale_h1_findings(report) == ["F2"]  # the stub cites p1.seo.h1 in F2
    reworded = report.model_copy(deep=True)
    reworded.findings[1].evidence_ids = ["p1.seo.title"]
    assert headline.stale_h1_findings(reworded) == []
    reworded.findings[4].recommendation = "Add a single descriptive <h1> to the home page."
    assert headline.stale_h1_findings(reworded) == ["F5"]
    reworded.findings[4].recommendation = "Keep the existing h1 and shorten the title."
    assert headline.stale_h1_findings(reworded) == []


async def test_finding_disappears_end_to_end_with_stub_auditors(settings, stub_models):
    result = await headline.finding_disappears(make_task(settings, stub_models))
    assert result["before_reports_missing_h1"]["pass"] and result["after_stops_recommending_h1"]["pass"]
    assert result["after_still_flags_noindex"]["pass"]
    # The stub reports three failing checks per specialist, so with the <h1> fixed the next one takes its place.
    assert result["findings_after"] == result["findings_before"]


async def test_goal_aware_priorities_compares_ai_lead_and_fallback_on_the_same_findings(settings, stub_models):
    asked = []

    def classify(messages, info):
        prompt = messages[0].parts[0].content
        asked.append(prompt.split("\n", 1)[0])
        ids = [finding["id"] for finding in json.loads(prompt.split("Findings:\n", 1)[1])]
        args = {"finding_ids": [*ids[-1:], "F404"], "reason": "stub"}
        return ModelResponse(parts=[ToolCallPart(tool_name=info.output_tools[0].name, args=args)])

    result = await headline.goal_aware_priorities(make_task(settings, stub_models), FunctionModel(classify))
    assert len(asked) == 3 and {"maintenance plan" in q for q in asked} == {True, False}
    assert any("book a repair" in q for q in asked) and any("wholesale" in q for q in asked)
    # The stub auditors find nothing wrong with the well-built bike-shop page, so there is nothing to surface,
    # and an id the classifier invents ("F404") is dropped rather than believed.
    assert result["plan_goal_raises_missing_signup"] == {"pass": False, "findings": [], "why": "stub"}
    assert result["ordinary_recognises_booking_link"]["pass"]
    assert not result["ai_lead_ranks_it_top_three"]["pass"] and result["comparison"] == "neither ranking surfaces it"
    assert result["trivial"] and result["findings_to_rank"] == 0
    # The harder variant has real competition: ten stub findings, and the stub classifier picks the last one.
    hard = result["harder_variant"]
    assert hard["findings_to_rank"] == 10 and hard["finding_exists"] and list(hard["missing_path_findings"]) == ["F10"]
    assert hard["ai_lead_rank"] is None and not hard["ai_lead_top_three"]  # the stub lead ranks F1-F3 only
    # All stub findings share one severity and effort, so plain ranking leaves the last finding last.
    assert hard["fallback_rank"] == 10 and not hard["fallback_top_three"]


def test_first_rank_is_one_based_and_none_when_unranked():
    assert headline.first_rank(["F4", "F2", "F9"], ["F9", "F2"]) == 2
    assert headline.first_rank(["F4"], ["F1"]) is None and headline.first_rank([], []) is None


async def test_evidence_and_action_grading_report_counts_and_a_concrete_failure(report):
    partly = {"verdict": "partly_supported", "page_ok": False, "measurement_ok": True, "causal_claim": "none",
              "problem": "names a page the evidence does not cover"}  # fmt: skip
    graded = await headline.grade_evidence(report, grader(partly))
    assert graded["counts"] == {"supported": 0, "partly_supported": 3, "unsupported": 0}  # the stub lead ranks three
    assert graded["one_concrete_failure"]["problem"] == partly["problem"]
    assert "not yet reviewed by a person" in graded["graded_by"]

    actions = await headline.grade_actionability(report, grader({"where": True, "what": True, "verify": False,
                                                                 "missing": "no way to confirm"}))  # fmt: skip
    assert actions["fully_actionable"] == 0 and actions["of"] == 3
    assert actions["parts_present"] == {"where": 3, "what": 3, "verify": 0}

    sheet = headline.review_sheet(report, graded, actions)
    assert sheet.count("**Human grade:** ") == 3 and "verify NO" in sheet and "page WRONG" in sheet
    lines = headline.headline_lines({"evidence_supports_claim": graded, "actionable_top_three": actions})
    assert lines[0].startswith("1 evidence supports claim: 0 supported, 3 partly") and "model-graded" in lines[1]
