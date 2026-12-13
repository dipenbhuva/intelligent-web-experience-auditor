"""Regression tests: pin the behaviour of the whole pipeline against golden files.

The unit tests say each part is right. These say nothing *changed*: the same fixture site must
yield byte-for-byte the same evidence, scores and report structure as the reviewed golden copy.
A refactor (including one made by the complexity-optimizer agent) that alters output fails here.

When a change is intended, review the diff and run:  uv run pytest -m regression --update-golden
"""

import json
from pathlib import Path

import pytest

from tests.conftest import ORIGIN
from web_auditor.checks import run_checks, score_dimensions
from web_auditor.models import AuditRequest
from web_auditor.report_md import to_markdown
from web_auditor.service import AuditService

pytestmark = pytest.mark.regression
GOLDEN = Path(__file__).parent / "golden"


def assert_matches_golden(name: str, actual: str, request: pytest.FixtureRequest) -> None:
    path = GOLDEN / name
    if request.config.getoption("--update-golden"):
        path.write_text(actual, encoding="utf-8")
        return
    assert path.exists(), f"{path} is missing; create it with --update-golden and review it."
    assert actual == path.read_text(encoding="utf-8"), f"{name} changed. Review the diff, then --update-golden."


def as_json(data) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def stable(report: dict) -> dict:
    """Blank the fields that legitimately differ between runs (ids, clocks, timings)."""
    report = {**report, "id": "<id>", "created_at": "<time>", "duration_ms": 0}
    report["pages"] = [{**page, "elapsed_ms": 0} for page in report["pages"]]
    report["telemetry"] = [{**row, "duration_ms": 0} for row in report["telemetry"]]
    report["evidence"] = [
        {**item, "summary": "<timing>", "data": {}} if item["check"] == "response-time" else item
        for item in report["evidence"]
    ]
    return report


def test_evidence_for_fixture_site(home_page, about_page, request):
    evidence = run_checks([home_page, about_page])
    actual = as_json({
        "evidence": [item.model_dump(mode="json") for item in evidence],
        "scores": [score.model_dump(mode="json") for score in score_dimensions(evidence)],
    })  # fmt: skip
    assert_matches_golden("evidence.json", actual, request)


async def test_full_report_for_fixture_site(settings, stub_models, site_transport, request):
    service = AuditService(settings, stub_models, site_transport)
    job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=2))
    async for _ in service.events(job.id):
        pass
    assert job.status == "done", job.error
    assert_matches_golden("report.json", as_json(stable(job.report.model_dump(mode="json"))), request)

    markdown = to_markdown(job.report.model_copy(update={"created_at": job.report.created_at.replace(
        year=2026, month=1, day=1, hour=0, minute=0)}))  # fmt: skip
    assert_matches_golden("report.md", markdown, request)


async def test_runs_are_repeatable(settings, stub_models, site_transport):
    async def one_run() -> dict:
        service = AuditService(settings, stub_models, site_transport)
        job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=2))
        async for _ in service.events(job.id):
            pass
        return stable(job.report.model_dump(mode="json"))

    assert await one_run() == await one_run()
