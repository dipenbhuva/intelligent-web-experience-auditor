"""Deterministic checks: PageFacts -> Evidence.

Everything here is plain code with fixed thresholds, so the same page always yields the same
evidence. This is the "observed" half of the audit. The agents interpret it; they cannot add to it.

Each check is a small function returning one `Observation` (or None when it does not apply).
Evidence ids are stable and readable: `p1.seo.title` = page 1, SEO, the title check.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from itertools import islice, pairwise
from typing import Any

from web_auditor.models import Dimension, DimensionScore, Evidence, PageFacts, PageSnapshot, Status

MAX_SAMPLES = 4
# The content specialist reads this much of each page, and it is the same text a reader can open
# under the finding: what the AI saw and what it may cite are one and the same.
PAGE_TEXT_CHARS = 6000
GENERIC_LINK_TEXT = frozenset({"click here", "here", "read more", "more", "learn more", "link", "this"})
CTA_VERBS = ("get", "start", "try", "book", "buy", "contact", "sign", "request", "download", "subscribe", "join",
             "schedule", "talk", "demo", "shop", "order", "apply")  # fmt: skip

_SHORT = {
    Dimension.SEO: "seo",
    Dimension.ACCESSIBILITY: "a11y",
    Dimension.PERFORMANCE: "perf",
    Dimension.CONTENT: "content",
}
_STATUS_CREDIT = {Status.PASS: 1.0, Status.WARN: 0.5, Status.FAIL: 0.0}


@dataclass
class Page:
    snapshot: PageSnapshot
    facts: PageFacts


@dataclass
class Observation:
    status: Status
    summary: str
    snippet: str | None = None
    data: dict[str, Any] = field(default_factory=dict)


Check = Callable[[Page], Observation | None]


@dataclass(frozen=True)
class CheckSpec:
    name: str
    dimension: Dimension
    run: Check
    weight: int = 1


def _samples(items: Iterable[str]) -> str | None:
    return "\n".join(islice(items, MAX_SAMPLES)) or None


def _length_check(label: str, value: str | None, low: int, high: int) -> Observation:
    if not value:
        return Observation(Status.FAIL, f"No {label} found.")
    size = len(value)
    data = {"length": size, "recommended": [low, high]}
    if low <= size <= high:
        return Observation(Status.PASS, f"{label.capitalize()} is {size} characters.", value, data)
    problem = "short" if size < low else "long"
    return Observation(Status.WARN, f"{label.capitalize()} is {size} characters, {problem} for the usual "
                       f"{low}-{high} range.", value, data)  # fmt: skip


# --------------------------------------------------------------------------- SEO


def check_title(page: Page) -> Observation:
    return _length_check("<title>", page.facts.title, 15, 60)


def check_meta_description(page: Page) -> Observation:
    return _length_check("meta description", page.facts.meta_description, 70, 160)


def check_h1(page: Page) -> Observation:
    h1s = [h.text for h in page.facts.headings if h.level == 1]
    if len(h1s) == 1:
        return Observation(Status.PASS, "Exactly one <h1>.", h1s[0])
    if not h1s:
        return Observation(Status.FAIL, "No <h1> on the page.")
    return Observation(Status.WARN, f"{len(h1s)} <h1> elements; one main heading is the convention.", _samples(h1s),
                       {"count": len(h1s)})  # fmt: skip


def check_canonical(page: Page) -> Observation:
    canonical = page.facts.canonical
    if canonical:
        return Observation(Status.PASS, "Canonical URL declared.", canonical)
    return Observation(Status.WARN, 'No <link rel="canonical">.')


def check_indexable(page: Page) -> Observation:
    directives = ", ".join(filter(None, (page.facts.robots_meta, page.snapshot.headers.get("x-robots-tag"))))
    if "noindex" in directives.lower():
        return Observation(Status.FAIL, "Page asks search engines not to index it (noindex).", directives)
    return Observation(Status.PASS, "No noindex directive in meta robots or X-Robots-Tag.", directives or None)


def check_open_graph(page: Page) -> Observation:
    wanted = ("og:title", "og:description", "og:image")
    missing = [key for key in wanted if key not in page.facts.open_graph]
    present = "\n".join(f"{k}: {v}" for k, v in page.facts.open_graph.items() if k in wanted) or None
    if not missing:
        return Observation(Status.PASS, "Open Graph title, description and image are set.", present)
    status = Status.FAIL if len(missing) == len(wanted) else Status.WARN
    return Observation(status, f"Missing Open Graph tags: {', '.join(missing)}.", present, {"missing": missing})


def check_structured_data(page: Page) -> Observation:
    types = page.facts.json_ld_types
    if types:
        return Observation(Status.PASS, f"JSON-LD structured data present: {', '.join(types)}.", data={"types": types})
    return Observation(Status.WARN, "No JSON-LD structured data in the HTML.")


# --------------------------------------------------------------------------- accessibility


def check_lang(page: Page) -> Observation:
    lang = page.facts.lang
    if lang:
        return Observation(Status.PASS, f'Document language declared: lang="{lang}".')
    return Observation(Status.FAIL, "<html> has no lang attribute.")


def check_image_alt(page: Page) -> Observation | None:
    images = page.facts.images
    if not images:
        return None
    missing = [img.snippet for img in images if img.alt is None]
    data = {"images": len(images), "missing_alt": len(missing)}
    if not missing:
        return Observation(Status.PASS, f"All {len(images)} images have an alt attribute.", data=data)
    return Observation(Status.FAIL, f"{len(missing)} of {len(images)} images have no alt attribute.",
                       _samples(missing), data)  # fmt: skip


def check_form_labels(page: Page) -> Observation | None:
    fields = page.facts.fields
    if not fields:
        return None
    unlabelled = [f.snippet for f in fields if not f.labelled]
    data = {"fields": len(fields), "unlabelled": len(unlabelled)}
    if not unlabelled:
        return Observation(Status.PASS, f"All {len(fields)} form fields have a label.", data=data)
    return Observation(Status.FAIL, f"{len(unlabelled)} of {len(fields)} form fields have no programmatic label.",
                       _samples(unlabelled), data)  # fmt: skip


def check_control_names(page: Page) -> Observation:
    unnamed = page.facts.unnamed_controls
    if not unnamed:
        return Observation(Status.PASS, "Every link and button has an accessible name.")
    return Observation(Status.FAIL, f"{len(unnamed)} links or buttons have no accessible name.", _samples(unnamed),
                       {"count": len(unnamed)})  # fmt: skip


def check_heading_order(page: Page) -> Observation | None:
    headings = page.facts.headings
    if not headings:
        return None
    skips = [
        f"h{prev.level} “{prev.text[:50]}” -> h{cur.level} “{cur.text[:50]}”"
        for prev, cur in pairwise(headings)
        if cur.level > prev.level + 1
    ]
    if not skips:
        return Observation(Status.PASS, f"Heading levels descend without skipping ({len(headings)} headings).")
    return Observation(Status.WARN, f"Heading levels skip {len(skips)} time(s).", _samples(skips),
                       {"skips": len(skips)})  # fmt: skip


def check_zoom(page: Page) -> Observation:
    viewport = (page.facts.viewport or "").replace(" ", "").lower()
    if not viewport:
        return Observation(Status.FAIL, "No viewport meta tag; the page will not adapt to phones.")
    # Parsed, not substring-matched: "maximum-scale=10" and "maximum-scale=1.5" must not look like "=1".
    directives = dict(part.split("=", 1) for part in viewport.split(",") if "=" in part)
    if directives.get("user-scalable") in ("no", "0") or _as_float(directives.get("maximum-scale"), 10.0) < 2:
        return Observation(Status.FAIL, "Viewport meta tag blocks or limits pinch-zoom.", page.facts.viewport)
    return Observation(Status.PASS, "Viewport is set and zoom is allowed.", page.facts.viewport)


def _as_float(value: str | None, default: float) -> float:
    try:
        return float(value) if value else default
    except ValueError:
        return default


def check_link_text(page: Page) -> Observation | None:
    links = page.facts.links
    if not links:
        return None
    generic = [f"“{link.text}” -> {link.href}" for link in links if link.text.lower() in GENERIC_LINK_TEXT]
    if not generic:
        return Observation(Status.PASS, f"None of the {len(links)} links use generic text such as “click here”.")
    return Observation(Status.WARN, f"{len(generic)} links use generic text that says nothing out of context.",
                       _samples(generic), {"count": len(generic)})  # fmt: skip


# --------------------------------------------------------------------------- performance
# Measured from the audit server with one request and no JavaScript. Not a lab run and not field data.


def check_response_time(page: Page) -> Observation:
    ms = page.snapshot.elapsed_ms
    status = Status.PASS if ms <= 800 else Status.WARN if ms <= 1800 else Status.FAIL
    return Observation(status, f"HTML document arrived in {ms:.0f} ms (single request from the audit server).",
                       data={"elapsed_ms": ms, "thresholds_ms": [800, 1800]})  # fmt: skip


def check_html_size(page: Page) -> Observation:
    kb = page.snapshot.html_bytes / 1024
    status = Status.PASS if kb <= 100 else Status.WARN if kb <= 500 else Status.FAIL
    note = " (truncated at the fetch limit)" if page.snapshot.truncated else ""
    return Observation(status, f"HTML document is {kb:.0f} KB uncompressed{note}.", data={"html_kb": round(kb, 1)})


def check_compression(page: Page) -> Observation:
    encoding = page.snapshot.headers.get("content-encoding")
    if encoding:
        return Observation(Status.PASS, f"HTML is served compressed ({encoding}).", f"content-encoding: {encoding}")
    if page.snapshot.html_bytes < 1400:
        return Observation(Status.PASS, "No compression, but the document fits in one packet.")
    return Observation(Status.FAIL, "HTML is served without gzip/brotli compression (no Content-Encoding header).")


def check_caching(page: Page) -> Observation:
    headers = page.snapshot.headers
    cache_control = headers.get("cache-control")
    if cache_control:
        return Observation(Status.PASS, "Cache-Control header is set on the document.",
                           f"cache-control: {cache_control}")  # fmt: skip
    if "etag" in headers or "last-modified" in headers:
        return Observation(Status.WARN, "No Cache-Control; only a validator (ETag/Last-Modified) is sent.")
    return Observation(Status.WARN, "No caching headers on the HTML document.")


def check_blocking_scripts(page: Page) -> Observation:
    blocking = [s.src for s in page.facts.scripts if s.blocking and s.src]
    if not blocking:
        return Observation(Status.PASS, "No render-blocking external scripts in <head>.")
    status = Status.WARN if len(blocking) <= 2 else Status.FAIL
    return Observation(status, f"{len(blocking)} external scripts in <head> load without async or defer.",
                       _samples(blocking), {"count": len(blocking)})  # fmt: skip


def check_third_party_scripts(page: Page) -> Observation:
    scripts = page.facts.scripts
    third_party = [s.src for s in scripts if s.third_party and s.src]
    data = {"scripts": len(scripts), "third_party": len(third_party),
            "inline_kb": round(sum(s.inline_bytes for s in scripts) / 1024, 1)}  # fmt: skip
    status = Status.PASS if len(third_party) <= 5 else Status.WARN if len(third_party) <= 12 else Status.FAIL
    return Observation(status, f"{len(scripts)} scripts, {len(third_party)} from other hosts, "
                       f"{data['inline_kb']} KB inline.", _samples(third_party), data)  # fmt: skip


def check_image_dimensions(page: Page) -> Observation | None:
    images = page.facts.images
    if not images:
        return None
    unsized = [img.snippet for img in images if not img.has_dimensions]
    data = {"images": len(images), "without_dimensions": len(unsized)}
    if not unsized:
        return Observation(Status.PASS, f"All {len(images)} images declare width and height.", data=data)
    status = Status.WARN if len(unsized) * 2 <= len(images) else Status.FAIL
    return Observation(status, f"{len(unsized)} of {len(images)} images lack width/height, which can cause "
                       "layout shift while they load.", _samples(unsized), data)  # fmt: skip


def check_lazy_images(page: Page) -> Observation | None:
    below_fold = page.facts.images[3:]  # the first few are likely above the fold and should load eagerly
    if not below_fold:
        return None
    eager = [img.snippet for img in below_fold if not img.lazy]
    data = {"candidates": len(below_fold), "not_lazy": len(eager)}
    if not eager:
        return Observation(Status.PASS, 'Images after the first three use loading="lazy".', data=data)
    status = Status.WARN if len(eager) * 2 <= len(below_fold) else Status.FAIL
    return Observation(status, f'{len(eager)} of {len(below_fold)} images after the first three do not use '
                       'loading="lazy".', _samples(eager), data)  # fmt: skip


# --------------------------------------------------------------------------- content
# Mostly raw material for the content agent: what the page actually says.


def check_word_count(page: Page) -> Observation:
    words = page.facts.word_count
    if words < 150:
        return Observation(Status.WARN, f"Only {words} words of visible text in the HTML (may be rendered by "
                           "JavaScript, which this audit does not run).", data={"words": words})  # fmt: skip
    return Observation(Status.PASS, f"{words} words of visible text.", data={"words": words})


def observe_outline(page: Page) -> Observation | None:
    headings = page.facts.headings
    if not headings:
        return Observation(Status.WARN, "The page has no headings at all.")
    outline = "\n".join(f"{'  ' * (h.level - 1)}h{h.level}: {h.text}" for h in headings[:25])
    return Observation(Status.INFO, f"Heading outline ({len(headings)} headings).", outline)


def observe_calls_to_action(page: Page) -> Observation:
    seen: dict[str, None] = {}  # ordered set: first appearance wins, O(1) membership
    for link in page.facts.links:
        text = link.text
        if text and len(text) <= 40 and text.lower().startswith(CTA_VERBS):
            seen.setdefault(text)
    if not seen:
        return Observation(Status.WARN, "No link text that reads as a call to action was found.")
    return Observation(Status.INFO, f"{len(seen)} distinct call-to-action labels.", _samples(seen),
                       {"labels": list(seen)[:12]})  # fmt: skip


def observe_page_text(page: Page) -> Observation | None:
    text = page.facts.text
    if not text:
        return None
    shown = min(len(text), PAGE_TEXT_CHARS)
    scope = "All" if shown == len(text) else "First"
    return Observation(Status.INFO, f"{scope} {shown} characters of visible text, in source order.", text[:shown])


CHECKS: tuple[CheckSpec, ...] = (
    CheckSpec("title", Dimension.SEO, check_title, 3),
    CheckSpec("meta-description", Dimension.SEO, check_meta_description, 2),
    CheckSpec("h1", Dimension.SEO, check_h1, 2),
    CheckSpec("canonical", Dimension.SEO, check_canonical),
    CheckSpec("indexable", Dimension.SEO, check_indexable, 3),
    CheckSpec("open-graph", Dimension.SEO, check_open_graph),
    CheckSpec("structured-data", Dimension.SEO, check_structured_data),
    CheckSpec("lang", Dimension.ACCESSIBILITY, check_lang, 2),
    CheckSpec("image-alt", Dimension.ACCESSIBILITY, check_image_alt, 3),
    CheckSpec("form-labels", Dimension.ACCESSIBILITY, check_form_labels, 3),
    CheckSpec("control-names", Dimension.ACCESSIBILITY, check_control_names, 3),
    CheckSpec("heading-order", Dimension.ACCESSIBILITY, check_heading_order),
    CheckSpec("zoom", Dimension.ACCESSIBILITY, check_zoom, 2),
    CheckSpec("link-text", Dimension.ACCESSIBILITY, check_link_text),
    CheckSpec("response-time", Dimension.PERFORMANCE, check_response_time, 3),
    CheckSpec("html-size", Dimension.PERFORMANCE, check_html_size),
    CheckSpec("compression", Dimension.PERFORMANCE, check_compression, 2),
    CheckSpec("caching", Dimension.PERFORMANCE, check_caching),
    CheckSpec("blocking-scripts", Dimension.PERFORMANCE, check_blocking_scripts, 3),
    CheckSpec("third-party-scripts", Dimension.PERFORMANCE, check_third_party_scripts, 2),
    CheckSpec("image-dimensions", Dimension.PERFORMANCE, check_image_dimensions, 2),
    CheckSpec("lazy-images", Dimension.PERFORMANCE, check_lazy_images),
    # Content is judged by the specialist from the page's own words; a pass rate over three
    # counting rules would be a number without meaning, so these carry no weight (score = None).
    CheckSpec("word-count", Dimension.CONTENT, check_word_count, 0),
    CheckSpec("outline", Dimension.CONTENT, observe_outline, 0),
    CheckSpec("calls-to-action", Dimension.CONTENT, observe_calls_to_action, 0),
    CheckSpec("page-text", Dimension.CONTENT, observe_page_text, 0),
)


def run_checks(pages: list[Page]) -> list[Evidence]:
    """Every check on every page: O(pages x checks), each check linear in the page's facts."""
    evidence: list[Evidence] = []
    for number, page in enumerate(pages, start=1):
        for spec in CHECKS:
            observation = spec.run(page)
            if observation is None:
                continue
            evidence.append(
                Evidence(
                    id=f"p{number}.{_SHORT[spec.dimension]}.{spec.name}",
                    dimension=spec.dimension,
                    check=spec.name,
                    status=observation.status,
                    page_url=page.facts.url,
                    summary=observation.summary,
                    snippet=observation.snippet,
                    data=observation.data,
                    weight=spec.weight,
                )
            )
    return evidence


def score_dimensions(evidence: list[Evidence]) -> list[DimensionScore]:
    """Weighted pass rate per dimension, in one pass. INFO and zero-weight items are neither scored nor counted."""
    earned = dict.fromkeys(Dimension, 0.0)
    possible = dict.fromkeys(Dimension, 0)
    counts = {dimension: dict.fromkeys(_STATUS_CREDIT, 0) for dimension in Dimension}
    for item in evidence:
        credit = _STATUS_CREDIT.get(item.status)
        if credit is None or item.weight == 0:  # INFO items and unweighted sources (content, PageSpeed)
            continue
        earned[item.dimension] += credit * item.weight
        possible[item.dimension] += item.weight
        counts[item.dimension][item.status] += 1
    return [
        DimensionScore(
            dimension=dimension,
            score=round(100 * earned[dimension] / possible[dimension]) if possible[dimension] else None,
            passed=counts[dimension][Status.PASS],
            warned=counts[dimension][Status.WARN],
            failed=counts[dimension][Status.FAIL],
        )
        for dimension in Dimension
    ]
