import pytest
from fastapi.testclient import TestClient

from tests.conftest import ORIGIN
from web_auditor.api import create_app
from web_auditor.service import AuditService


@pytest.fixture
def client(settings, stub_models, site_transport):
    with TestClient(create_app(settings, AuditService(settings, stub_models, site_transport))) as test_client:
        yield test_client


def test_health_and_static_page(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    page = client.get("/")
    assert page.status_code == 200 and "Run audit" in page.text
    assert client.get("/static/app.js").status_code == 200


@pytest.mark.parametrize("url", ["ftp://example.com", "localhost", "x"])
def test_invalid_urls_are_rejected_before_any_work(client, url):
    response = client.post("/api/audits", json={"url": url})
    assert response.status_code == 422


def test_max_pages_is_bounded(client):
    assert client.post("/api/audits", json={"url": "example.com", "max_pages": 50}).status_code == 422


def test_unknown_audit_is_404(client):
    assert client.get("/api/audits/000000000000").status_code == 404
    assert client.get("/api/audits/..%2F..%2Fsecret").status_code == 404
    assert client.get("/api/audits/000000000000/events").status_code == 404


def test_event_stream_for_a_stored_audit_ends_with_its_outcome(settings, stub_models, site_transport):
    with TestClient(create_app(settings, AuditService(settings, stub_models, site_transport))) as first:
        audit_id = first.post("/api/audits", json={"url": f"{ORIGIN}/", "max_pages": 1}).json()["id"]
        first.get(f"/api/audits/{audit_id}/events")
    # A restarted server knows the audit only from disk.
    with TestClient(create_app(settings, AuditService(settings, stub_models, site_transport))) as restarted:
        stream = restarted.get(f"/api/audits/{audit_id}/events").text
    assert stream.startswith("event: done")


def test_full_audit_over_http(client):
    started = client.post("/api/audits", json={"url": f"{ORIGIN}/", "max_pages": 2})
    assert started.status_code == 202
    audit_id = started.json()["id"]

    stream = client.get(f"/api/audits/{audit_id}/events").text  # returns once the job has finished
    assert "event: progress" in stream and stream.rstrip().splitlines()[-2] == "event: done"
    assert '"report"' not in stream  # the final frame is small; the report is fetched separately

    job = client.get(f"/api/audits/{audit_id}").json()
    assert job["status"] == "done" and job["report"]["findings"]

    markdown = client.get(f"/api/audits/{audit_id}/report.md").text
    assert markdown.startswith(f"# Web audit: {ORIGIN}/") and "## Fix first" in markdown
    assert client.get("/api/audits").json()[0]["id"] == audit_id
