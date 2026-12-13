"""Google PageSpeed Insights as a second source of evidence.

Our own checks read the server's HTML and never run JavaScript. PageSpeed Insights loads the page
in a real (emulated mobile) Chrome with Lighthouse, and adds real-user field data from the Chrome
UX Report when Google has enough of it. That fills the largest gap in the audit: Core Web Vitals,
rendered accessibility (colour contrast, ARIA) and what Lighthouse thinks is worth fixing.

`fetch_pagespeed` does the one network call. `parse_pagespeed` is a pure function that turns the
response into `Evidence` (ids start with `psi.`) plus a small summary for the UI, so it can be
tested against a saved response.
"""

import logging
from typing import Any
from urllib.parse import quote

import httpx

from web_auditor.config import Settings
from web_auditor.models import Dimension, Evidence, PageSpeedMetric, PageSpeedSummary, Status

logger = logging.getLogger(__name__)

ENDPOINT = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
CATEGORIES = ("performance", "accessibility", "best-practices", "seo")
MAX_AUDITS_PER_CATEGORY = 6
MAX_SAMPLES = 3

# Lighthouse audit id -> (our short id, label)
LAB_METRICS = {
    "largest-contentful-paint": ("lcp", "Largest Contentful Paint"),
    "cumulative-layout-shift": ("cls", "Cumulative Layout Shift"),
    "total-blocking-time": ("tbt", "Total Blocking Time"),
    "first-contentful-paint": ("fcp", "First Contentful Paint"),
    "speed-index": ("speed-index", "Speed Index"),
}
# CrUX metric key -> (our short id, label, unit, divisor applied to the reported percentile)
FIELD_METRICS = {
    "LARGEST_CONTENTFUL_PAINT_MS": ("field-lcp", "Largest Contentful Paint", "ms", 1),
    "INTERACTION_TO_NEXT_PAINT": ("field-inp", "Interaction to Next Paint", "ms", 1),
    "CUMULATIVE_LAYOUT_SHIFT_SCORE": ("field-cls", "Cumulative Layout Shift", "", 100),
}
FIELD_STATUS = {"FAST": Status.PASS, "AVERAGE": Status.WARN, "SLOW": Status.FAIL}
# Lighthouse category -> (dimension, id segment). Best-practices has no matching dimension: score only.
CATEGORY_DIMENSION = {
    "performance": (Dimension.PERFORMANCE, "perf"),
    "accessibility": (Dimension.ACCESSIBILITY, "a11y"),
    "seo": (Dimension.SEO, "seo"),
}
SEGMENT = dict(CATEGORY_DIMENSION.values())
SCORED_MODES = frozenset({"binary", "numeric", "metricSavings"})


class PageSpeedUnavailable(Exception):
    """PageSpeed could not be used for this audit. The message is safe to show in the report."""


async def fetch_pagespeed(
    url: str, settings: Settings, transport: httpx.AsyncBaseTransport | None = None
) -> dict[str, Any]:
    """Run PageSpeed Insights (mobile) for one URL and return the raw JSON. Takes 15-40 seconds."""
    params = [("url", url), ("strategy", "mobile"), *(("category", category) for category in CATEGORIES)]
    # The key travels in a header, not the query string, so it never lands in a traced or logged URL.
    headers = {}
    if settings.pagespeed_api_key:
        headers["X-Goog-Api-Key"] = settings.pagespeed_api_key.get_secret_value()
    try:
        async with httpx.AsyncClient(transport=transport, timeout=settings.pagespeed_timeout_s) as client:
            response = await client.get(ENDPOINT, params=params, headers=headers)
    except httpx.TimeoutException as exc:
        raise PageSpeedUnavailable(f"it did not answer within {settings.pagespeed_timeout_s:g}s") from exc
    except httpx.HTTPError as exc:
        raise PageSpeedUnavailable(f"the request failed ({type(exc).__name__})") from exc

    if response.status_code == 429:
        hint = "" if settings.pagespeed_api_key else " Set PAGESPEED_API_KEY (free) to get your own quota."
        raise PageSpeedUnavailable(f"Google's quota for this key is used up.{hint}")
    if response.status_code >= 400:
        raise PageSpeedUnavailable(f"Google answered HTTP {response.status_code}")
    try:
        payload = response.json()
    except ValueError as exc:
        raise PageSpeedUnavailable("Google returned a response that is not JSON") from exc
    if "lighthouseResult" not in payload:
        raise PageSpeedUnavailable("the response contained no Lighthouse result")
    return payload


def parse_pagespeed(payload: dict[str, Any], url: str) -> tuple[PageSpeedSummary, list[Evidence]]:
    """Turn a PageSpeed response into a UI summary and citable evidence. Pure; one pass per section."""
    lighthouse = payload["lighthouseResult"]
    audits: dict[str, dict] = lighthouse.get("audits", {})
    categories: dict[str, dict] = lighthouse.get("categories", {})
    page_url = lighthouse.get("finalUrl") or url

    evidence: list[Evidence] = []
    metrics: list[PageSpeedMetric] = []

    def add(dimension: Dimension, name: str, status: Status, summary: str, snippet: str | None = None, **data):
        evidence.append(
            Evidence(
                id=f"psi.{SEGMENT[dimension]}.{name}",
                dimension=dimension,
                check=f"pagespeed:{name}",
                status=status,
                page_url=page_url,
                summary=summary,
                snippet=snippet,
                data=data,
                weight=0,  # shown and citable, but our own check score stays our own
            )
        )

    # Category scores (0-100).
    scores = {
        name: round(category["score"] * 100)
        for name, category in categories.items()
        if category.get("score") is not None
    }
    for name, (dimension, _) in CATEGORY_DIMENSION.items():
        if name in scores:
            line = f"Lighthouse {name} score: {scores[name]}/100 (Google PageSpeed, mobile lab run)."
            add(dimension, "score", _status(scores[name] / 100), line, score=scores[name])

    # Lab metrics from the Lighthouse run.
    for audit_id, (short, label) in LAB_METRICS.items():
        audit = audits.get(audit_id)
        if not audit or audit.get("numericValue") is None:
            continue
        status = _status(audit.get("score"))
        display = audit.get("displayValue") or f"{audit['numericValue']:.0f}"
        metrics.append(PageSpeedMetric(id=short, label=label, display=display, status=status, source="lab"))
        add(Dimension.PERFORMANCE, short, status, f"{label}: {display} (Lighthouse lab run, emulated mobile).",
            value=round(audit["numericValue"], 3), unit=audit.get("numericUnit"))  # fmt: skip

    # Field data: what real Chrome users experienced over the last 28 days, when Google has enough of it.
    field = payload.get("loadingExperience") or {}
    field_metrics: dict[str, dict] = field.get("metrics") or {}
    for key, (short, label, unit, divisor) in FIELD_METRICS.items():
        metric = field_metrics.get(key)
        if not metric or metric.get("percentile") is None:
            continue
        value = metric["percentile"] / divisor
        display = f"{value / 1000:.1f} s" if unit == "ms" and value >= 1000 else f"{value:g} {unit}".strip()
        category = metric.get("category", "")
        status = FIELD_STATUS.get(category, Status.INFO)
        metrics.append(PageSpeedMetric(id=short, label=label, display=display, status=status, source="field"))
        add(Dimension.PERFORMANCE, short, status,
            f"Real users, 75th percentile over 28 days: {label} {display} ({category.lower() or 'unrated'}).",
            value=value, unit=unit, category=category)  # fmt: skip
    if not field_metrics:
        no_field_data = "Google has no real-user (Chrome UX Report) data for this URL; only lab numbers exist."
        add(Dimension.PERFORMANCE, "field-data", Status.INFO, no_field_data)

    # What Lighthouse says is wrong, per category: the heaviest-weighted failing audits first.
    covered = LAB_METRICS.keys()
    for name, (dimension, _) in CATEGORY_DIMENSION.items():
        failing = []
        for ref in categories.get(name, {}).get("auditRefs", []):
            audit = audits.get(ref["id"])
            if not audit or ref["id"] in covered or audit.get("scoreDisplayMode") not in SCORED_MODES:
                continue
            score = audit.get("score")
            if score is not None and score < 0.9:
                failing.append((-(ref.get("weight") or 0), score, audit))
        failing.sort(key=lambda entry: entry[:2])  # O(k log k) over the handful of failing audits
        for _, score, audit in failing[:MAX_AUDITS_PER_CATEGORY]:
            display, samples = audit.get("displayValue"), _samples(audit)
            if dimension is Dimension.PERFORMANCE and not display and not samples:
                continue  # e.g. "Forced reflow" with no figure and no culprit: nothing a reader could act on
            title = f"Lighthouse: {audit['title'].rstrip('.')}" + (f" ({display})." if display else ".")
            add(dimension, audit["id"], _status(score), title, samples, score=score)

    summary = PageSpeedSummary(
        url=page_url,
        strategy="mobile",
        lighthouse_version=lighthouse.get("lighthouseVersion"),
        fetched_at=lighthouse.get("fetchTime"),
        categories=scores,
        metrics=metrics,
        field_overall=field.get("overall_category") if field_metrics else None,
        report_url=f"https://pagespeed.web.dev/analysis?url={quote(page_url, safe='')}",
    )
    return summary, evidence


def _status(score: float | None) -> Status:
    """Lighthouse's own bands: 90+ good, 50-89 needs improvement, below 50 poor."""
    if score is None:
        return Status.INFO
    return Status.PASS if score >= 0.9 else Status.WARN if score >= 0.5 else Status.FAIL


def _samples(audit: dict) -> str | None:
    """Up to three offending elements or URLs from an audit's details table."""
    picked: list[str] = []
    for item in (audit.get("details") or {}).get("items") or []:
        if not isinstance(item, dict):
            continue
        node = item.get("node") if isinstance(item.get("node"), dict) else {}
        sample = node.get("snippet") or item.get("url") or item.get("source")
        if isinstance(sample, str) and sample:
            picked.append(sample[:240])
            if len(picked) == MAX_SAMPLES:
                break
    return "\n".join(picked) or None
