import pytest
from pydantic_ai.models.function import FunctionModel

from tests.conftest import (
    always_hallucinating,
    hallucinating_then_corrected,
    specialist_stub,
    synthesizer_stub,
)
from web_auditor.agents import (
    fallback_synthesis,
    run_specialist,
    run_synthesizer,
    specialist_prompt,
    synthesis_prompt,
)
from web_auditor.checks import run_checks, score_dimensions
from web_auditor.grounding import GroundingContext
from web_auditor.models import Dimension, Finding


@pytest.fixture
def audit_inputs(home_page):
    evidence = run_checks([home_page])
    facts = [home_page.facts]
    return evidence, facts, GroundingContext.build(evidence, facts)


def finding(fid: str, severity: str, effort: str) -> Finding:
    return Finding(id=fid, dimension=Dimension.SEO, title=fid, severity=severity, basis="observed",
                   evidence_ids=["e"], observation="o", impact="i", recommendation="r", verification="v", effort=effort,
                   confidence=0.5)  # fmt: skip


async def test_specialist_returns_grounded_findings(audit_inputs, settings):
    evidence, facts, grounding = audit_inputs
    result = await run_specialist(Dimension.SEO, evidence, grounding, FunctionModel(specialist_stub), settings)
    assert result.telemetry.status == "ok" and result.telemetry.grounding_retries == 0
    assert [d.evidence_ids for d in result.drafts] == [["p1.seo.meta-description"], ["p1.seo.h1"]]
    assert result.telemetry.requests == 1 and result.telemetry.input_tokens > 0


async def test_hallucinated_evidence_is_sent_back_and_corrected(audit_inputs, settings):
    evidence, facts, grounding = audit_inputs
    model = FunctionModel(hallucinating_then_corrected)
    result = await run_specialist(Dimension.SEO, evidence, grounding, model, settings)
    assert result.telemetry.status == "ok"
    assert result.telemetry.grounding_retries == 1 and result.telemetry.requests == 2
    assert all(eid in grounding.evidence_ids for d in result.drafts for eid in d.evidence_ids)
    assert grounding.rejections == []  # each run gets a private copy; the shared context is untouched


async def test_persistent_hallucination_fails_the_agent_not_the_audit(audit_inputs, settings):
    evidence, facts, grounding = audit_inputs
    model = FunctionModel(always_hallucinating)
    result = await run_specialist(Dimension.SEO, evidence, grounding, model, settings)
    assert result.telemetry.status == "failed" and result.drafts == []
    assert result.telemetry.grounding_retries == settings.agent_retries + 1
    assert result.telemetry.error


async def test_specialist_without_evidence_is_skipped(audit_inputs, settings):
    _, facts, grounding = audit_inputs
    result = await run_specialist(Dimension.SEO, [], grounding, FunctionModel(specialist_stub), settings)
    assert result.telemetry.status == "skipped"


def test_the_page_text_reaches_the_content_specialist_only_as_citable_evidence(audit_inputs):
    evidence, facts, _ = audit_inputs
    seo_only = [item for item in evidence if item.dimension is Dimension.SEO]
    assert "We roast small batches" not in specialist_prompt(seo_only)
    content_only = [item for item in evidence if item.dimension is Dimension.CONTENT]
    prompt = specialist_prompt(content_only)
    # No side channel: the words appear exactly once, inside the evidence item a finding can cite.
    assert '"id": "p1.content.page-text"' in prompt and prompt.count("We roast small batches") == 1
    assert "<page_text" not in prompt


def test_fallback_ranks_by_severity_then_effort():
    findings = [finding("F1", "low", "low"), finding("F2", "critical", "high"), finding("F3", "high", "medium"),
                finding("F4", "high", "low")]  # fmt: skip
    synthesis = fallback_synthesis(findings, [])
    assert [p.finding_id for p in synthesis.priorities] == ["F2", "F4", "F3", "F1"]
    assert synthesis.quick_wins == ["F4", "F1"] and synthesis.source == "fallback"


async def test_synthesizer_uses_model_output(settings):
    findings = [finding("F1", "low", "low"), finding("F2", "high", "low")]
    synthesis, telemetry = await run_synthesizer(findings, [], FunctionModel(synthesizer_stub), settings)
    assert synthesis.source == "ai" and telemetry.status == "ok"
    assert [p.finding_id for p in synthesis.priorities] == ["F1", "F2"]


async def test_synthesizer_that_invents_ids_falls_back_to_code(settings):
    def invents(messages, info):
        from tests.conftest import _answer

        return _answer(info, {"executive_summary": "x", "priorities": [{"finding_id": "F99", "rationale": "r"}]})

    findings = [finding("F1", "low", "low"), finding("F2", "high", "low")]
    synthesis, telemetry = await run_synthesizer(findings, [], FunctionModel(invents), settings)
    assert synthesis.source == "fallback" and telemetry.status == "failed"
    assert [p.finding_id for p in synthesis.priorities] == ["F2", "F1"]


async def test_synthesizer_with_no_findings_makes_no_model_call(settings):
    def must_not_run(messages, info):
        raise AssertionError("model was called")

    synthesis, telemetry = await run_synthesizer([], [], FunctionModel(must_not_run), settings)
    assert telemetry.status == "skipped" and synthesis.priorities == []


def test_synthesis_prompt_contains_scores_and_ids_only_from_input(audit_inputs):
    evidence, _, _ = audit_inputs
    prompt = synthesis_prompt([finding("F1", "low", "low")], score_dimensions(evidence))
    assert '"id": "F1"' in prompt and '"dimension": "seo"' in prompt


def test_claude_models_are_pinned_to_one_host_so_a_retry_keeps_its_signed_thinking(settings):
    from pydantic import SecretStr

    from web_auditor.agents import build_model

    keyed = settings.model_copy(update={"openrouter_api_key": SecretStr("test-key")})
    assert build_model("anthropic/claude-sonnet-5.5", keyed).settings == {
        "openrouter_provider": {"only": ["anthropic"]}
    }
    assert build_model("openai/gpt-6.3-astra", keyed).settings is None  # other families route freely
    assert build_model("anthropic:claude-sonnet-5-5", settings) == "anthropic:claude-sonnet-5-5"  # no OpenRouter key
