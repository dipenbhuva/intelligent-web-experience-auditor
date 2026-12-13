import io

import pytest
from fastapi.testclient import TestClient
from pypdf import PdfReader

from tests.conftest import ORIGIN
from web_auditor.api import create_app
from web_auditor.models import AuditReport, AuditRequest
from web_auditor.report_pdf import to_pdf
from web_auditor.service import AuditService


@pytest.fixture
async def report(settings, stub_models, site_transport) -> AuditReport:
    service = AuditService(settings, stub_models, site_transport)
    job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=2))
    async for _ in service.events(job.id):
        pass
    return job.report


def text_of(pdf: bytes) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(pdf)).pages)


def test_pdf_contains_the_entire_report(report):
    pdf = to_pdf(report)
    assert pdf.startswith(b"%PDF")
    text = text_of(pdf)
    for section in ("northwind.test", "Scores from Pane's checks", "Google PageSpeed Insights", "Fix first",
                    "Findings", "All observations", "Run details", "What this audit did not look at"):  # fmt: skip
        assert section in text, section
    # Every finding, every observation and every limitation is in the document, not a sample of them.
    assert all(finding.title in text for finding in report.findings)
    assert all(item.id in text for item in report.evidence)
    assert all(row.agent in text for row in report.telemetry)
    assert "Largest Contentful Paint" in text and "5.8 s (poor)" in text
    assert "WHAT THIS SITE IS FOR, AS THE AI READ IT" in text and "Stub coffee roastery" in text


def test_pdf_metadata_and_page_numbers(report):
    reader = PdfReader(io.BytesIO(to_pdf(report)))
    assert reader.metadata.title == "Web audit: northwind.test"
    pages = len(reader.pages)
    assert pages > 1 and f"{pages} / {pages}" in reader.pages[-1].extract_text()


def test_pdf_survives_text_the_fonts_cannot_draw(report):
    odd = report.model_copy(deep=True)
    odd.findings[0].title = "Emoji 🚀 and 漢字 and العربية in a title"
    odd.findings[0].quote = "tabs\tand “curly quotes” — and a very long unbroken token " + "x" * 400
    odd.evidence[0].snippet = "<div data-x='" + "y" * 3000 + "'>"
    text = text_of(to_pdf(odd))
    assert "Emoji ? and ?? and" in text  # replaced, not crashed


def test_pdf_for_an_audit_with_no_findings_and_no_pagespeed(report):
    bare = report.model_copy(update={"findings": [], "pagespeed": None})
    bare.synthesis.priorities, bare.synthesis.quick_wins = [], []
    text = text_of(to_pdf(bare))
    assert "No PageSpeed data in this audit" in text and "Nothing to prioritise" in text


def test_pdf_download_endpoint(settings, stub_models, site_transport):
    with TestClient(create_app(settings, AuditService(settings, stub_models, site_transport))) as client:
        audit_id = client.post("/api/audits", json={"url": f"{ORIGIN}/", "max_pages": 1}).json()["id"]
        client.get(f"/api/audits/{audit_id}/events")
        response = client.get(f"/api/audits/{audit_id}/report.pdf")
        assert response.status_code == 200 and response.content.startswith(b"%PDF")
        assert response.headers["content-type"] == "application/pdf"
        assert response.headers["content-disposition"] == 'attachment; filename="pane-audit-northwind.test.pdf"'
        assert client.get("/api/audits/000000000000/report.pdf").status_code == 404
