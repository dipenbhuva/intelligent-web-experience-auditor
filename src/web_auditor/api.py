"""HTTP layer: a small JSON API, a server-sent-events stream for progress, and the static UI."""

import asyncio
import re
from collections.abc import AsyncIterator
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from opentelemetry.instrumentation.asgi import OpenTelemetryMiddleware

from web_auditor.config import Settings, get_settings
from web_auditor.fetcher import AuditError, normalize_url
from web_auditor.models import AuditJob, AuditRequest
from web_auditor.observability import configure_observability
from web_auditor.report_md import to_markdown
from web_auditor.report_pdf import to_pdf
from web_auditor.service import AuditService

STATIC_DIR = Path(__file__).parent / "static"
_SAFE_FILENAME = re.compile(r"[^A-Za-z0-9.-]+")  # the host comes from the audited URL; keep the header clean


def create_app(settings: Settings | None = None, service: AuditService | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_observability(settings)
    audits = service or AuditService(settings)

    app = FastAPI(title="Pane — web experience auditor", version="0.1.0")
    # One server span per request, exported through Logfire's tracer provider. The plain ASGI
    # middleware is used because logfire.instrument_fastapi() 6.2 crashes on startup with FastAPI 0.168.
    app.add_middleware(OpenTelemetryMiddleware, excluded_urls="static/.*,healthz", exclude_spans=["send", "receive"])

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/audits", status_code=202)
    async def start_audit(request: AuditRequest) -> dict[str, str]:
        try:
            request.url = normalize_url(request.url)
        except AuditError as exc:
            raise HTTPException(422, str(exc)) from exc
        job = audits.start(request)
        return {"id": job.id, "url": job.url}

    @app.get("/api/audits")
    async def recent_audits() -> list[dict]:
        return audits.recent()

    @app.get("/api/audits/{audit_id}")
    async def get_audit(audit_id: str) -> AuditJob:
        return _found(audits.get(audit_id))

    @app.get("/api/audits/{audit_id}/report.md", response_class=PlainTextResponse)
    async def get_markdown(audit_id: str) -> str:
        job = _found(audits.get(audit_id))
        if job.report is None:
            raise HTTPException(409, "This audit has no report yet.")
        return to_markdown(job.report)

    @app.get("/api/audits/{audit_id}/report.pdf")
    async def get_pdf(audit_id: str) -> Response:
        job = _found(audits.get(audit_id))
        if job.report is None:
            raise HTTPException(409, "This audit has no report yet.")
        # Laying out ~20 pages takes a second or two of CPU: keep it off the event loop.
        pdf = await asyncio.to_thread(to_pdf, job.report)
        host = urlsplit(job.report.url).hostname or "site"
        filename = f"pane-audit-{_SAFE_FILENAME.sub('-', host)}.pdf"
        return Response(pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="{filename}"'})  # fmt: skip

    @app.get("/api/audits/{audit_id}/events")
    async def stream_events(audit_id: str) -> StreamingResponse:
        _found(audits.get(audit_id))

        async def frames() -> AsyncIterator[str]:
            async for item in audits.events(audit_id):
                name = "progress" if not isinstance(item, AuditJob) else item.status
                # The final frame carries only the outcome; the client then fetches the report once.
                body = item.model_dump_json(exclude={"report", "events"} if isinstance(item, AuditJob) else None)
                yield f"event: {name}\ndata: {body}\n\n"

        return StreamingResponse(frames(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})

    @app.get("/", include_in_schema=False)
    async def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    return app


def _found(job: AuditJob | None) -> AuditJob:
    if job is None:
        raise HTTPException(404, "No audit with that id.")
    return job
