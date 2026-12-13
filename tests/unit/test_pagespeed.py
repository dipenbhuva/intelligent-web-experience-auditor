import json

import httpx
import pytest
from pydantic import SecretStr

from tests.conftest import ORIGIN, PAGESPEED_FIXTURE
from web_auditor.models import Dimension, Status
from web_auditor.pagespeed import PageSpeedUnavailable, fetch_pagespeed, parse_pagespeed


@pytest.fixture
def payload() -> dict:
    return json.loads(PAGESPEED_FIXTURE.read_text(encoding="utf-8"))


def by_id(evidence):
    return {item.id: item for item in evidence}


def test_summary_has_category_scores_and_a_link_back_to_google(payload):
    summary, _ = parse_pagespeed(payload, f"{ORIGIN}/")
    assert summary.categories == {"performance": 46, "accessibility": 81, "best-practices": 96, "seo": 92}
    assert summary.field_overall == "AVERAGE" and summary.lighthouse_version == "12.8.0"
    assert summary.report_url == "https://pagespeed.web.dev/analysis?url=https%3A%2F%2Fnorthwind.test%2F"


def test_lab_metrics_use_lighthouse_bands(payload):
    summary, evidence = parse_pagespeed(payload, f"{ORIGIN}/")
    found = by_id(evidence)
    assert found["psi.perf.lcp"].status is Status.FAIL and "5.8 s" in found["psi.perf.lcp"].summary
    assert found["psi.perf.cls"].status is Status.WARN and found["psi.perf.cls"].data["value"] == 0.187
    assert found["psi.perf.tbt"].status is Status.PASS
    assert found["psi.perf.score"].status is Status.FAIL and found["psi.a11y.score"].status is Status.WARN
    assert [m.id for m in summary.metrics if m.source == "lab"] == ["lcp", "cls", "tbt", "fcp", "speed-index"]


def test_field_data_is_reported_separately_from_lab_data(payload):
    summary, evidence = parse_pagespeed(payload, f"{ORIGIN}/")
    found = by_id(evidence)
    assert found["psi.perf.field-lcp"].status is Status.WARN and "3.1 s" in found["psi.perf.field-lcp"].summary
    assert found["psi.perf.field-inp"].status is Status.PASS and "180 ms" in found["psi.perf.field-inp"].summary
    # CrUX reports CLS multiplied by 100.
    assert found["psi.perf.field-cls"].data["value"] == 0.27 and found["psi.perf.field-cls"].status is Status.FAIL
    assert "Real users" in found["psi.perf.field-lcp"].summary
    assert [m.id for m in summary.metrics if m.source == "field"] == ["field-lcp", "field-inp", "field-cls"]


def test_missing_field_data_is_stated_not_invented(payload):
    del payload["loadingExperience"]
    summary, evidence = parse_pagespeed(payload, f"{ORIGIN}/")
    assert summary.field_overall is None and not [m for m in summary.metrics if m.source == "field"]
    assert by_id(evidence)["psi.perf.field-data"].status is Status.INFO


def test_only_failing_scored_audits_become_evidence(payload):
    found = by_id(parse_pagespeed(payload, f"{ORIGIN}/")[1])
    assert found["psi.a11y.color-contrast"].dimension is Dimension.ACCESSIBILITY
    assert found["psi.perf.render-blocking-resources"].summary.endswith("(Est savings of 1,240 ms).")
    assert found["psi.a11y.color-contrast"].summary.endswith("contrast ratio.")  # no doubled full stop
    assert found["psi.seo.meta-description"].status is Status.FAIL
    for absent in (
        "psi.a11y.image-alt",  # passed
        "psi.a11y.aria-hidden-body",  # not applicable
        "psi.perf.server-response-time",  # informative only
        "psi.perf.uses-text-compression",  # passed
        "psi.perf.largest-contentful-paint",
    ):  # already reported as the lcp metric
        assert absent not in found  # fmt: skip


def test_samples_are_real_elements_capped_at_three(payload):
    contrast = by_id(parse_pagespeed(payload, f"{ORIGIN}/")[1])["psi.a11y.color-contrast"]
    assert contrast.snippet.splitlines() == [
        '<a href="/subscribe">Start a subscription</a>', '<p class="muted">Subscriptions pause any time.</p>',
        "<span>three</span>"]  # fmt: skip
    blocking = by_id(parse_pagespeed(payload, f"{ORIGIN}/")[1])["psi.perf.render-blocking-resources"]
    assert blocking.snippet.startswith("https://northwind.test/js/vendor.js")


def test_evidence_ids_are_unique_and_never_scored(payload):
    evidence = parse_pagespeed(payload, f"{ORIGIN}/")[1]
    assert len({item.id for item in evidence}) == len(evidence)
    assert all(item.id.startswith("psi.") and item.weight == 0 for item in evidence)


def test_heaviest_failing_audits_come_first_and_the_list_is_capped(payload):
    lighthouse = payload["lighthouseResult"]
    for n in range(10):
        lighthouse["audits"][f"extra-{n}"] = {"id": f"extra-{n}", "title": f"Extra {n}", "score": 0,
                                              "scoreDisplayMode": "binary"}  # fmt: skip
        lighthouse["categories"]["accessibility"]["auditRefs"].append({"id": f"extra-{n}", "weight": n})
    a11y = [item.id for item in parse_pagespeed(payload, f"{ORIGIN}/")[1]
            if item.dimension is Dimension.ACCESSIBILITY and not item.id.endswith(".score")]  # fmt: skip
    assert a11y[:3] == ["psi.a11y.extra-9", "psi.a11y.extra-8", "psi.a11y.color-contrast"] and len(a11y) == 6


async def test_api_key_travels_in_a_header_never_in_the_url(settings):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"], seen["key"] = str(request.url), request.headers.get("x-goog-api-key")
        return httpx.Response(200, text=PAGESPEED_FIXTURE.read_text(encoding="utf-8"))

    keyed = settings.model_copy(update={"pagespeed_api_key": SecretStr("test-key-123")})
    await fetch_pagespeed(f"{ORIGIN}/", keyed, httpx.MockTransport(handler))
    assert seen["key"] == "test-key-123" and "test-key-123" not in seen["url"]
    assert "strategy=mobile" in seen["url"] and seen["url"].count("category=") == 4


@pytest.mark.parametrize(
    ("response", "message"),
    [(httpx.Response(429), "quota"),
     (httpx.Response(500), "HTTP 500"),
     (httpx.Response(200, text="<html>"), "not JSON"),
     (httpx.Response(200, json={"id": "x"}), "no Lighthouse result")],
)  # fmt: skip
async def test_unusable_answers_become_pagespeed_unavailable(settings, response, message):
    with pytest.raises(PageSpeedUnavailable, match=message):
        await fetch_pagespeed(f"{ORIGIN}/", settings, httpx.MockTransport(lambda request: response))


async def test_timeout_becomes_pagespeed_unavailable(settings):
    def slow(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("slow")

    with pytest.raises(PageSpeedUnavailable, match="did not answer"):
        await fetch_pagespeed(f"{ORIGIN}/", settings, httpx.MockTransport(slow))
