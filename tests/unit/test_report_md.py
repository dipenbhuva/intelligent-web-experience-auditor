from tests.conftest import ORIGIN
from web_auditor.models import AuditRequest
from web_auditor.report_md import to_markdown
from web_auditor.service import AuditService


async def test_markdown_report_lists_scores_priorities_findings_and_limits(settings, stub_models, site_transport):
    service = AuditService(settings, stub_models, site_transport)
    job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=1))
    async for _ in service.events(job.id):
        pass
    markdown = to_markdown(job.report)
    assert "| content | n/a |" in markdown
    assert "1. **" in markdown and "### F1 · " in markdown
    assert "- `p1." in markdown  # evidence is cited by id
    assert markdown.rstrip().endswith(job.report.limitations[-1])
