"""Runs audits in the background and keeps their state.

Jobs live in memory (bounded); finished reports are also written to disk as JSON so they survive
a restart and can be shared as sample output.
"""

import asyncio
import contextvars
import logging
import re
from collections import OrderedDict
from collections.abc import AsyncIterator
from itertools import islice
from pathlib import Path

import httpx
import logfire

from web_auditor import observability as obs
from web_auditor.agents import ModelRegistry
from web_auditor.config import Settings
from web_auditor.fetcher import AuditError
from web_auditor.models import AuditJob, AuditReport, AuditRequest, ProgressEvent
from web_auditor.pipeline import build_graph, new_audit_id

logger = logging.getLogger(__name__)

MAX_JOBS_IN_MEMORY = 50
_AUDIT_ID = re.compile(r"[0-9a-f]{12}")


class AuditService:
    def __init__(
        self,
        settings: Settings,
        models: ModelRegistry | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = settings
        self._graph = build_graph(settings, models or ModelRegistry.from_settings(settings), transport)
        self._jobs: OrderedDict[str, AuditJob] = OrderedDict()  # insertion-ordered: O(1) eviction of the oldest
        self._changed: dict[str, asyncio.Condition] = {}
        self._tasks: set[asyncio.Task[None]] = set()  # strong refs so running audits are not garbage-collected

    # ---- commands ---------------------------------------------------------

    def start(self, request: AuditRequest) -> AuditJob:
        goal = (request.goal or "").strip() or None
        job = AuditJob(id=new_audit_id(), url=request.url, goal=goal)
        self._jobs[job.id] = job
        self._changed[job.id] = asyncio.Condition()
        self._evict_finished()
        # A fresh context: the audit is its own trace, not a 60-second child of the 2 ms request that started it.
        task = asyncio.create_task(
            self._run(job, request.max_pages or self._settings.max_pages), context=contextvars.Context()
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return job

    async def _run(self, job: AuditJob, max_pages: int) -> None:
        token = obs.audit_id_var.set(job.id)
        outcome = "failed"
        try:
            # Baggage puts audit_id on every span below (stages, agents, model calls), not only on this one,
            # so "everything for audit X" is one filter in Logfire.
            with (
                logfire.set_baggage(audit_id=job.id),
                obs.timed_span("audit {url}", url=job.url, audit_id=job.id, max_pages=max_pages) as elapsed_ms,
            ):
                logger.info(
                    "audit started", extra={"url": job.url, "max_pages": max_pages, "goal_stated": bool(job.goal)}
                )
                try:
                    report = await self._execute(job, max_pages)
                    report.duration_ms = elapsed_ms()
                    job.report, job.status, outcome = report, "done", "done"
                    self._save(report)
                    logger.info("audit finished", extra={"findings": len(report.findings),
                                                         "duration_ms": report.duration_ms})  # fmt: skip
                except AuditError as exc:
                    job.status, job.error, outcome = "failed", str(exc), "rejected"
                    logger.warning("audit rejected: %s", exc)
                except Exception:
                    job.status, job.error = "failed", "The audit failed unexpectedly. The error has been logged."
                    logger.exception("audit crashed")
                obs.audits_total.add(1, {"outcome": outcome})
                obs.audit_duration.record(elapsed_ms(), {"outcome": outcome})
        finally:
            obs.audit_id_var.reset(token)
            await self._notify(job.id)

    async def _execute(self, job: AuditJob, max_pages: int) -> AuditReport:
        inputs = {"audit_id": job.id, "url": job.url, "goal": job.goal, "max_pages": max_pages}
        report: AuditReport | None = None
        async for mode, chunk in self._graph.astream(inputs, stream_mode=["custom", "updates"]):
            if mode == "custom":
                job.events.append(ProgressEvent(**chunk))
                await self._notify(job.id)
            elif "synthesize" in chunk:
                report = chunk["synthesize"]["report"]
        if report is None:
            raise RuntimeError("graph finished without a report")
        return report

    # ---- queries ----------------------------------------------------------

    def get(self, audit_id: str) -> AuditJob | None:
        job = self._jobs.get(audit_id)
        if job is None and (report := self._load(audit_id)):
            job = AuditJob(id=report.id, url=report.url, status="done", report=report)
        return job

    async def events(self, audit_id: str) -> AsyncIterator[ProgressEvent | AuditJob]:
        """Yield progress events as they happen, then the finished job. Replays from the start for late joiners."""
        job = self._jobs.get(audit_id)
        if job is None:
            # Finished before a restart or evicted from memory: nothing to replay, but the stream
            # must still end with the outcome or the client would wait on an empty response.
            if stored := self.get(audit_id):
                yield stored
            return
        changed = self._changed[audit_id]
        sent = 0
        while job.status == "running" or sent < len(job.events):
            async with changed:
                await changed.wait_for(lambda seen=sent: len(job.events) > seen or job.status != "running")
            for event in job.events[sent:]:
                yield event
            sent = len(job.events)
        yield job

    def recent(self, limit: int = 8) -> list[dict]:
        directory = self._settings.report_dir
        if not directory.is_dir():
            return []
        newest_first = sorted(directory.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        # Lazy: unreadable files are skipped rather than counted, and loading stops at `limit`.
        readable = (report for path in newest_first if (report := self._load(path.stem)))
        return [
            {"id": r.id, "url": r.url, "created_at": r.created_at, "findings": len(r.findings)}
            for r in islice(readable, limit)
        ]

    # ---- internals --------------------------------------------------------

    async def _notify(self, audit_id: str) -> None:
        if changed := self._changed.get(audit_id):
            async with changed:
                changed.notify_all()

    def _evict_finished(self) -> None:
        while len(self._jobs) > MAX_JOBS_IN_MEMORY:
            oldest_id, oldest = next(iter(self._jobs.items()))
            if oldest.status == "running":
                break
            del self._jobs[oldest_id]
            self._changed.pop(oldest_id, None)

    def _path(self, audit_id: str) -> Path | None:
        # Ids come from the URL path; only our own id format may touch the filesystem.
        return self._settings.report_dir / f"{audit_id}.json" if _AUDIT_ID.fullmatch(audit_id) else None

    def _save(self, report: AuditReport) -> None:
        path = self._path(report.id)
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        except OSError:
            logger.exception("could not persist report", extra={"path": str(path)})

    def _load(self, audit_id: str) -> AuditReport | None:
        path = self._path(audit_id)
        if path is None or not path.is_file():
            return None
        try:
            return AuditReport.model_validate_json(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            logger.exception("could not read stored report", extra={"path": str(path)})
            return None
