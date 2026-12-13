"""Run the evaluation suite:  uv run python -m evals.run

It runs the real audit pipeline with real models against saved pages, scores every audit against
its answer key, prints a table, writes evals/results/<label>.json and, when LOGFIRE_TOKEN is set,
sends the experiment and every underlying agent trace to Logfire.

Compare models by running it twice and reading the two result files side by side:
  uv run python -m evals.run --label sonnet
  uv run python -m evals.run --label haiku --specialist-model anthropic/claude-haiku-5.5

Costs real model calls: five audits plus the judge calls per run, per repeat.
"""

import argparse
import asyncio
import gzip
import json
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import httpx
from pydantic_evals import Dataset
from pydantic_evals.reporting import EvaluationReport

from evals.dataset import Expectation, Site, build_cases
from evals.evaluators import code_evaluators, judged_evaluators
from web_auditor.agents import ModelRegistry, build_model
from web_auditor.config import Settings
from web_auditor.models import AuditReport, AuditRequest
from web_auditor.observability import configure_observability
from web_auditor.service import AuditService

RESULTS = Path(__file__).parent / "results"


def site_transport(site: Site) -> httpx.MockTransport:
    """Serve the case's files as if they were a live website (and PageSpeed, when the case has a saved answer)."""

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "www.googleapis.com" and site.pagespeed:
            return httpx.Response(200, text=site.pagespeed.read_text(encoding="utf-8"))
        page = site.pages.get(request.url.path)
        if page is None:
            return httpx.Response(404, text="not found")
        headers = {"content-type": "text/html; charset=utf-8", "cache-control": "max-age=600"}
        body = page.read_bytes()
        if site.compressed:
            headers["content-encoding"] = "gzip"
            body = gzip.compress(body)
        return httpx.Response(200, content=body, headers=headers)

    return httpx.MockTransport(handler)


def make_task(settings: Settings, models: ModelRegistry | None = None):
    """The function under evaluation: one Site in, one AuditReport out, through the unmodified pipeline."""

    async def audit(site: Site) -> AuditReport:
        with tempfile.TemporaryDirectory() as scratch:  # eval runs must not appear under "earlier audits"
            case_settings = settings.model_copy(
                update={
                    "allow_private_hosts": True,  # the case hosts are served in-process and do not resolve
                    "pagespeed_enabled": site.pagespeed is not None,
                    "report_dir": Path(scratch),
                }
            )
            service = AuditService(case_settings, models, site_transport(site))
            job = service.start(AuditRequest(url=f"{site.origin}/", max_pages=site.max_pages, goal=site.goal))
            async for _ in service.events(job.id):
                pass
        if job.report is None:
            raise RuntimeError(f"audit failed: {job.error}")
        return job.report

    return audit


def build_dataset(judge_model=None) -> Dataset[Site, AuditReport, Expectation]:
    evaluators = code_evaluators()
    if judge_model is not None:
        evaluators += judged_evaluators(judge_model)
    return Dataset(name="pane-audit-quality", cases=build_cases(), evaluators=evaluators)


def summarise(report: EvaluationReport, label: str, settings: Settings) -> dict:
    """A small, diff-friendly record of the run. One pass over the cases."""
    cases = {}
    for case in report.cases:
        scores = {name: result.value for name, result in case.scores.items()}
        checks = {name: result.value for name, result in case.assertions.items()}
        reasons = {
            name: result.reason
            for name, result in {**case.scores, **case.assertions}.items()
            if result.reason and result.value is not True
        }
        cases[case.name] = {"scores": scores, "checks": checks, "notes": reasons,
                            "seconds": round(case.task_duration, 1)}  # fmt: skip
    passed = sum(value is True for case in cases.values() for value in case["checks"].values())
    total = sum(len(case["checks"]) for case in cases.values())
    recalls = [case["scores"]["issue_recall"] for case in cases.values() if "issue_recall" in case["scores"]]
    return {
        "label": label,
        "run_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "specialist_model": settings.specialist_model,
        "synthesis_model": settings.synthesis_model,
        "checks_passed": f"{passed}/{total}",
        "mean_issue_recall": round(sum(recalls) / len(recalls), 3) if recalls else None,
        "errors": [failure.name for failure in report.failures],
        "cases": cases,
    }


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--label", default="latest", help="name of the result file and of the experiment in Logfire")
    parser.add_argument("--specialist-model", help="override AUDITOR_SPECIALIST_MODEL for this run")
    parser.add_argument("--synthesis-model", help="override AUDITOR_SYNTHESIS_MODEL for this run")
    parser.add_argument("--repeat", type=int, default=1, help="run every case this many times (model output varies)")
    parser.add_argument("--no-judge", action="store_true", help="skip the LLM-judged evaluators")
    args = parser.parse_args()

    overrides = {key: value for key in ("specialist_model", "synthesis_model") if (value := getattr(args, key))}
    settings = Settings().model_copy(update={"console_traces": False, **overrides})
    configure_observability(settings)

    judge = None if args.no_judge else build_model(settings.synthesis_model, settings)
    report = await build_dataset(judge).evaluate(
        make_task(settings),
        name=args.label,
        max_concurrency=2,
        repeat=args.repeat,
        metadata={"specialist_model": settings.specialist_model, "synthesis_model": settings.synthesis_model},
    )
    report.print(include_reasons=True, include_durations=True)

    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / f"{args.label}.json"
    path.write_text(json.dumps(summarise(report, args.label, settings), indent=2) + "\n", encoding="utf-8")
    print(f"\nSaved {path}")


if __name__ == "__main__":
    asyncio.run(main())
