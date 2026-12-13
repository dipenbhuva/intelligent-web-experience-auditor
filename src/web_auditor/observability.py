"""Logging, tracing and metrics in one place.

- Tracing: Logfire (OpenTelemetry). Pydantic AI and httpx are auto-instrumented, so every model
  request and every outbound fetch is a span. Without LOGFIRE_TOKEN nothing leaves the machine.
- Logging: the standard `logging` module, fanned out to Logfire and to a rotating JSON-lines file.
  Every record is stamped with the current audit id so one run can be grepped out of the file.
- Metrics: a handful of counters and histograms that answer "is this working and what does it cost".
"""

import json
import logging
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import UTC, datetime
from logging.handlers import RotatingFileHandler
from typing import Any

import logfire
from opentelemetry.trace import StatusCode

from web_auditor.config import Settings

SERVICE_NAME = "web-auditor"
audit_id_var: ContextVar[str | None] = ContextVar("audit_id", default=None)

# LogRecord attributes that are not user-supplied `extra` fields.
_RESERVED = frozenset(vars(logging.LogRecord("", 0, "", 0, "", (), None))) | {"message", "asctime", "audit_id"}


class AuditIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.audit_id = audit_id_var.get()
        return True


class JsonFormatter(logging.Formatter):
    """One JSON object per line. Never raises: a log call must not break an audit."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "audit_id": getattr(record, "audit_id", None),
        }
        payload.update({k: v for k, v in vars(record).items() if k not in _RESERVED})
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


async def _expected_responses_are_not_errors(span: Any, request: Any, response: Any) -> None:
    """A site without a robots.txt answers 404, and that is the normal case, not a failure.

    The HTTP client instrumentation marks every 4xx span as an error, which put a red mark on healthy
    audits and inflated the error rate in Logfire. Any other 4xx or 5xx is left as it is.
    """
    if response.status_code == 404 and str(request.url).endswith("/robots.txt"):
        span.set_status(StatusCode.OK)


_configured = False


def configure_observability(settings: Settings) -> None:
    """Idempotent: safe to call from the app factory and from tests."""
    global _configured
    if _configured:
        return

    logfire.configure(
        service_name=SERVICE_NAME,
        environment=settings.environment,
        token=settings.logfire_token.get_secret_value() if settings.logfire_token else None,
        send_to_logfire="if-token-present",
        console=logfire.ConsoleOptions(min_log_level="info") if settings.console_traces else False,
    )
    logfire.instrument_pydantic_ai()
    logfire.instrument_httpx(async_response_hook=_expected_responses_are_not_errors)

    root = logging.getLogger()
    root.setLevel(settings.log_level.upper())
    audit_filter = AuditIdFilter()

    to_logfire = logfire.LogfireLoggingHandler()
    to_logfire.addFilter(audit_filter)
    root.addHandler(to_logfire)

    try:
        settings.log_dir.mkdir(parents=True, exist_ok=True)
        to_file = RotatingFileHandler(settings.log_dir / "auditor.jsonl", maxBytes=5_000_000, backupCount=3)
        to_file.setFormatter(JsonFormatter())
        to_file.addFilter(audit_filter)
        root.addHandler(to_file)
    except OSError:
        logging.getLogger(__name__).warning("log directory not writable; file logging disabled", exc_info=True)

    # httpx logs every request at INFO; the httpx spans already cover that.
    for noisy in ("httpx", "httpx2", "httpcore", "fontTools"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    _configured = True


# --------------------------------------------------------------------------- metrics

audits_total = logfire.metric_counter("auditor.audits", unit="1", description="Audits finished, by outcome")
audit_duration = logfire.metric_histogram("auditor.audit.duration", unit="ms", description="End-to-end audit time")
stage_duration = logfire.metric_histogram("auditor.stage.duration", unit="ms", description="Time per pipeline stage")
findings_total = logfire.metric_counter("auditor.findings", unit="1", description="Grounded findings produced")
grounding_rejections = logfire.metric_counter(
    "auditor.grounding.rejections", unit="1", description="Model outputs sent back for citing missing evidence"
)
llm_tokens = logfire.metric_counter("auditor.llm.tokens", unit="1", description="Tokens used, by agent and direction")


@contextmanager
def timed_span(name: str, /, **attributes: Any):
    """A Logfire span that also yields a stopwatch: `with timed_span("x") as elapsed_ms: ...; elapsed_ms()`."""
    start = time.perf_counter()

    def elapsed_ms() -> float:
        return round((time.perf_counter() - start) * 1000, 1)

    with logfire.span(name, **attributes):
        yield elapsed_ms
