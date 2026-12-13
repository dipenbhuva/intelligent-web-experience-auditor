"""Opt-in end-to-end check against a real model and a real site.  uv run pytest -m live

Model output varies, so this asserts invariants (grounding holds, every stage ran), not exact text.
"""

import pytest
from pydantic_ai import models

from web_auditor.config import Settings
from web_auditor.models import AuditRequest
from web_auditor.service import AuditService

pytestmark = pytest.mark.live


async def test_live_audit_is_grounded(tmp_path, monkeypatch):
    settings = Settings(AUDITOR_REPORT_DIR=tmp_path, AUDITOR_LOG_DIR=tmp_path, AUDITOR_CONSOLE_TRACES=False)
    if not settings.openrouter_api_key:
        pytest.skip("OPENROUTER_API_KEY is not set")
    monkeypatch.setattr(models, "ALLOW_MODEL_REQUESTS", True)

    service = AuditService(settings)
    job = service.start(AuditRequest(url="https://example.com", max_pages=1))
    async for _ in service.events(job.id):
        pass

    assert job.status == "done", job.error
    report = job.report
    evidence_ids = {item.id for item in report.evidence}
    assert all(set(finding.evidence_ids) <= evidence_ids for finding in report.findings)
    assert all(row.status in ("ok", "skipped") for row in report.telemetry)
    assert report.synthesis.source == "ai" or not report.findings
