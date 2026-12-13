"""Shared fixtures: a fixture website served in-process, and deterministic stand-ins for the models.

No test in the default run touches the network or a real model. `ALLOW_MODEL_REQUESTS = False`
makes Pydantic AI raise if one ever tries.
"""

import json
import os
import re
from pathlib import Path

import httpx
import logfire
import pytest
from pydantic_ai import models
from pydantic_ai.messages import ModelMessage, ModelResponse, ToolCallPart, UserPromptPart
from pydantic_ai.models.function import AgentInfo, FunctionModel

from web_auditor.agents import ModelRegistry
from web_auditor.checks import Page
from web_auditor.config import Settings
from web_auditor.extractor import extract_facts
from web_auditor.models import Dimension, PageSnapshot

os.environ.setdefault("PYDANTIC_AI_NO_VERSION_CHECK", "1")  # no network of any kind in tests
os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
models.ALLOW_MODEL_REQUESTS = False
logfire.configure(send_to_logfire=False, console=False)

SITE = Path(__file__).parent / "fixtures" / "sample_site"
ORIGIN = "https://northwind.test"
PAGESPEED_FIXTURE = Path(__file__).parent / "fixtures" / "pagespeed.json"
ROUTES = {"/": "index.html", "/about": "about.html", "/robots.txt": "robots.txt"}
PAGE_HEADERS = {"content-type": "text/html; charset=utf-8", "cache-control": "max-age=600"}


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption("--update-golden", action="store_true", help="Rewrite golden files instead of comparing.")


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        openrouter_api_key=None,
        LOGFIRE_TOKEN=None,
        PAGESPEED_API_KEY=None,
        AUDITOR_ALLOW_PRIVATE_HOSTS=True,  # fixture hosts do not resolve; SSRF guard has its own tests
        AUDITOR_CONSOLE_TRACES=False,
        AUDITOR_LOG_DIR=tmp_path / "logs",
        AUDITOR_REPORT_DIR=tmp_path / "reports",
        AUDITOR_AGENT_RETRIES=2,
    )


def site_handler(request: httpx.Request) -> httpx.Response:
    if request.url.host == "www.googleapis.com":  # the PageSpeed Insights API
        return httpx.Response(200, text=PAGESPEED_FIXTURE.read_text(encoding="utf-8"))
    name = ROUTES.get(request.url.path)
    if name is None:
        return httpx.Response(404, text="not found")
    body = (SITE / name).read_text(encoding="utf-8")
    if name == "robots.txt":
        return httpx.Response(200, text=body, headers={"content-type": "text/plain"})
    return httpx.Response(200, text=body, headers=PAGE_HEADERS)


@pytest.fixture
def site_transport() -> httpx.MockTransport:
    return httpx.MockTransport(site_handler)


def snapshot_of(name: str, url: str, **overrides) -> PageSnapshot:
    html = (SITE / name).read_text(encoding="utf-8")
    fields = dict(requested_url=url, url=url, status_code=200, elapsed_ms=120.0, html=html,
                  html_bytes=len(html.encode()), headers=dict(PAGE_HEADERS))  # fmt: skip
    return PageSnapshot(**{**fields, **overrides})


@pytest.fixture
def home_page() -> Page:
    snapshot = snapshot_of("index.html", f"{ORIGIN}/")
    return Page(snapshot=snapshot, facts=extract_facts(snapshot))


@pytest.fixture
def about_page() -> Page:
    snapshot = snapshot_of("about.html", f"{ORIGIN}/about")
    return Page(snapshot=snapshot, facts=extract_facts(snapshot))


# --------------------------------------------------------------------------- stub models


def _user_prompt(messages: list[ModelMessage]) -> str:
    for part in messages[0].parts:
        if isinstance(part, UserPromptPart):
            return part.content
    raise AssertionError("no user prompt")


def _answer(info: AgentInfo, payload: dict) -> ModelResponse:
    return ModelResponse(parts=[ToolCallPart(tool_name=info.output_tools[0].name, args=payload)])


def _finding(evidence_id: str, title: str, **overrides) -> dict:
    base = dict(title=title, severity="medium", basis="observed", evidence_ids=[evidence_id], quote=None,
                observation="Seen in the cited evidence.", impact="Stub impact.", recommendation="Stub fix.",
                verification="Stub check.", effort="low", confidence=0.8)  # fmt: skip
    return {**base, **overrides}


def specialist_stub(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """One finding per failing evidence item (at most three), exactly as a careful model would cite them."""
    evidence = json.loads(re.search(r"<evidence>\n(.*?)\n</evidence>", _user_prompt(messages), re.S).group(1))
    failing = [item for item in evidence if item["status"] == "fail"][:3]
    findings = [_finding(item["id"], f"Fix {item['check']}") for item in failing]
    for item in evidence:
        if item["check"] == "page-text" and "small batches" in item.get("snippet", ""):
            findings.append(_finding(item["id"], "Opening line buries the offer", basis="inferred",
                                     quote="We roast small batches every Tuesday"))  # fmt: skip
    return _answer(info, {"summary": f"Stub summary of {len(evidence)} items.", "findings": findings})


def synthesizer_stub(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    ids = [finding["id"] for finding in json.loads(_user_prompt(messages))["findings"]]
    return _answer(info, {
        "executive_summary": f"Stub summary of {len(ids)} findings.",
        "priorities": [{"finding_id": fid, "rationale": "Stub rationale."} for fid in ids[:3]],
        "quick_wins": ids[:1],
    })  # fmt: skip


def profiler_stub(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """Quotes the first words of the first page, so it is grounded on whatever site the test serves."""
    prompt = _user_prompt(messages)
    text = re.search(r"\ntext: (.*)", prompt)
    words = text.group(1).split()[:6] if text else []
    stated = re.search(r"<stated_goal>(.*?)</stated_goal>", prompt, re.S)
    return _answer(info, {
        "business_type": "Stub coffee roastery", "audience": "People who drink coffee at home",
        "primary_goal": "signups", "goal_statement": stated.group(1) if stated else "Start a subscription.",
        "supporting_quotes": [" ".join(words)] if words else [], "confidence": 0.7,
    })  # fmt: skip


def hallucinating_then_corrected(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    """First answer cites an id that does not exist; after the validator's retry prompt it answers properly."""
    was_rejected = len(messages) > 1  # the validator's rejection comes back as a follow-up request
    if was_rejected:
        return specialist_stub(messages, info)
    return _answer(info, {"summary": "Made up.", "findings": [_finding("p9.seo.invented", "Invented problem")]})


def always_hallucinating(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
    return _answer(info, {"summary": "Made up.", "findings": [
        _finding("p1.seo.title", "Fabricated quote", quote="Words that are nowhere on the site")]})  # fmt: skip


@pytest.fixture
def stub_models() -> ModelRegistry:
    specialist = FunctionModel(specialist_stub, model_name="stub-specialist")
    return ModelRegistry(
        specialists=dict.fromkeys(Dimension, specialist),
        synthesizer=FunctionModel(synthesizer_stub, model_name="stub-lead"),
        profiler=FunctionModel(profiler_stub, model_name="stub-profiler"),
    )
