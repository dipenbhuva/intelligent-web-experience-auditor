import json
import logging

from tests.conftest import ORIGIN
from web_auditor.models import AuditRequest
from web_auditor.observability import AuditIdFilter, JsonFormatter, audit_id_var, timed_span
from web_auditor.service import AuditService


def make_record(**extra) -> logging.LogRecord:
    record = logging.LogRecord("web_auditor.test", logging.INFO, __file__, 1, "stage %s", ("crawl",), None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_json_log_line_has_message_extras_and_audit_id():
    token = audit_id_var.set("abc123abc123")
    try:
        record = make_record(duration_ms=12.5)
        AuditIdFilter().filter(record)
        line = json.loads(JsonFormatter().format(record))
    finally:
        audit_id_var.reset(token)
    assert line["message"] == "stage crawl" and line["level"] == "INFO"
    assert line["audit_id"] == "abc123abc123" and line["duration_ms"] == 12.5
    assert line["ts"].endswith("+00:00")


def test_json_formatter_survives_unserialisable_extras_and_includes_tracebacks():
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        record = make_record(weird=object())
        record.exc_info = sys.exc_info()
    line = json.loads(JsonFormatter().format(record))
    assert "ValueError: boom" in line["exception"] and "object object" in line["weird"]


def test_timed_span_measures_elapsed_time():
    with timed_span("unit {name}", name="x") as elapsed_ms:
        first = elapsed_ms()
    assert 0 <= first <= elapsed_ms()


async def test_an_audit_emits_one_trace_with_stage_and_agent_spans(capfire, settings, stub_models, site_transport):
    service = AuditService(settings, stub_models, site_transport)
    job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=1))
    async for _ in service.events(job.id):
        pass

    spans = capfire.exporter.exported_spans_as_dict()
    names = [span["name"] for span in spans]
    audit = next(span for span in spans if span["name"] == "audit {url}")
    assert audit["attributes"]["audit_id"] == job.id
    assert names.count("stage {stage}") == 9  # crawl, pagespeed, profile, inspect, four specialists, synthesize
    assert names.count("agent {agent}") == 6  # the profiler, four specialists, the lead
    children = [span for span in spans if span["name"] in ("stage {stage}", "agent {agent}")]
    assert {span["context"]["trace_id"] for span in children} == {audit["context"]["trace_id"]}  # one trace
    assert audit["parent"] is None  # the audit is the root of its trace, not a child of the HTTP request
    assert all(span["attributes"].get("audit_id") == job.id for span in children)  # filterable by audit id


async def test_audit_metrics_are_recorded(capfire, settings, stub_models, site_transport):
    service = AuditService(settings, stub_models, site_transport)
    job = service.start(AuditRequest(url=f"{ORIGIN}/", max_pages=1))
    async for _ in service.events(job.id):
        pass
    metrics = {metric["name"] for metric in capfire.get_collected_metrics()}
    assert {"auditor.audits", "auditor.audit.duration", "auditor.stage.duration", "auditor.findings",
            "auditor.llm.tokens"} <= metrics  # fmt: skip


async def test_a_missing_robots_txt_is_not_recorded_as_an_error():
    from opentelemetry.trace import StatusCode

    from web_auditor.observability import _expected_responses_are_not_errors as hook

    class Span:
        status = None

        def set_status(self, status):
            self.status = status

    class Info:
        def __init__(self, url=None, status_code=None):
            self.url, self.status_code = url, status_code

    async def status_after(url: str, code: int):
        span = Span()
        await hook(span, Info(url=url), Info(status_code=code))
        return span.status

    assert await status_after("https://shop.test/robots.txt", 404) is StatusCode.OK
    assert await status_after("https://shop.test/robots.txt", 500) is None  # a broken server is still an error
    assert await status_after("https://shop.test/missing-page", 404) is None  # and so is a missing page
