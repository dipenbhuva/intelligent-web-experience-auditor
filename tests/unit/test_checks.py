import pytest

from web_auditor.checks import CHECKS, Page, _length_check, run_checks, score_dimensions
from web_auditor.models import Dimension, Evidence, Status


def by_id(evidence: list[Evidence]) -> dict[str, Evidence]:
    return {item.id: item for item in evidence}


@pytest.mark.parametrize(
    ("value", "status"),
    [(None, Status.FAIL), ("", Status.FAIL), ("x" * 14, Status.WARN), ("x" * 15, Status.PASS),
     ("x" * 60, Status.PASS), ("x" * 61, Status.WARN)],
)  # fmt: skip
def test_length_check_boundaries(value, status):
    assert _length_check("<title>", value, 15, 60).status is status


@pytest.mark.parametrize(
    ("viewport", "status"),
    [("width=device-width, initial-scale=1", Status.PASS),
     ("width=device-width, maximum-scale=10", Status.PASS),
     ("width=device-width, maximum-scale=5.0", Status.PASS),
     ("width=device-width, maximum-scale=1", Status.FAIL),
     ("width=device-width, maximum-scale=1.5", Status.FAIL),
     ("width=device-width, user-scalable=0", Status.FAIL),
     ("width=device-width, User-Scalable = NO", Status.FAIL),
     ("width=device-width, maximum-scale=abc", Status.PASS),
     (None, Status.FAIL)],
)  # fmt: skip
def test_zoom_check_parses_the_viewport(home_page: Page, viewport, status):
    from web_auditor.checks import check_zoom

    page = Page(snapshot=home_page.snapshot, facts=home_page.facts.model_copy(update={"viewport": viewport}))
    assert check_zoom(page).status is status


def test_home_page_statuses(home_page: Page):
    found = by_id(run_checks([home_page]))
    expected = {
        "p1.seo.title": Status.WARN,  # "Northwind" is 9 characters
        "p1.seo.meta-description": Status.FAIL,
        "p1.seo.h1": Status.FAIL,
        "p1.seo.open-graph": Status.WARN,  # title only
        "p1.seo.structured-data": Status.PASS,
        "p1.a11y.lang": Status.FAIL,
        "p1.a11y.image-alt": Status.FAIL,
        "p1.a11y.form-labels": Status.FAIL,
        "p1.a11y.control-names": Status.FAIL,
        "p1.a11y.heading-order": Status.WARN,  # h2 -> h4
        "p1.a11y.zoom": Status.FAIL,
        "p1.a11y.link-text": Status.WARN,  # "Click here"
        "p1.perf.blocking-scripts": Status.WARN,  # two sync scripts in <head>
        "p1.perf.compression": Status.FAIL,
        "p1.perf.caching": Status.PASS,
        "p1.perf.image-dimensions": Status.FAIL,  # 4 of 6 unsized
        "p1.content.calls-to-action": Status.INFO,
    }
    assert {key: found[key].status for key in expected} == expected


def test_evidence_carries_real_excerpts(home_page: Page):
    found = by_id(run_checks([home_page]))
    assert '<img src="/img/cup.jpg"/>' in found["p1.a11y.image-alt"].snippet
    assert found["p1.a11y.image-alt"].data == {"images": 6, "missing_alt": 2}
    assert "/js/vendor.js" in found["p1.perf.blocking-scripts"].snippet
    assert found["p1.content.calls-to-action"].data["labels"] == ["Start a subscription", "Contact the roastery"]


def test_about_page_noindex_and_single_h1(about_page: Page):
    found = by_id(run_checks([about_page]))
    assert found["p1.seo.indexable"].status is Status.FAIL
    assert found["p1.seo.h1"].status is Status.PASS
    assert "p1.a11y.image-alt" not in found  # no images: the check does not apply


def test_ids_are_unique_and_numbered_per_page(home_page: Page, about_page: Page):
    evidence = run_checks([home_page, about_page])
    ids = [item.id for item in evidence]
    assert len(ids) == len(set(ids))
    assert {item.id.split(".")[0] for item in evidence} == {"p1", "p2"}
    assert all(item.page_url == about_page.facts.url for item in evidence if item.id.startswith("p2."))


def test_checks_are_deterministic(home_page: Page):
    assert run_checks([home_page]) == run_checks([home_page])


def _evidence(dimension: Dimension, status: Status, weight: int = 1) -> Evidence:
    return Evidence(id=f"x.{status}.{weight}", dimension=dimension, check="c", status=status, page_url="u",
                    summary="s", weight=weight)  # fmt: skip


def test_score_is_weighted_pass_rate():
    evidence = [
        _evidence(Dimension.SEO, Status.PASS, 3),
        _evidence(Dimension.SEO, Status.WARN, 2),
        _evidence(Dimension.SEO, Status.FAIL, 1),
        _evidence(Dimension.SEO, Status.INFO, 5),  # ignored
    ]
    seo = next(s for s in score_dimensions(evidence) if s.dimension is Dimension.SEO)
    assert seo.score == round(100 * (3 + 1) / 6)
    assert (seo.passed, seo.warned, seo.failed) == (1, 1, 1)


def test_dimension_without_scorable_checks_has_no_score(home_page: Page):
    scores = {s.dimension: s for s in score_dimensions(run_checks([home_page]))}
    assert scores[Dimension.CONTENT].score is None  # content checks carry no weight by design
    assert all(0 <= scores[d].score <= 100 for d in (Dimension.SEO, Dimension.ACCESSIBILITY, Dimension.PERFORMANCE))
    assert all(s.score is None for s in score_dimensions([]))


def test_every_dimension_has_checks():
    assert {spec.dimension for spec in CHECKS} == set(Dimension)
    names = [(spec.dimension, spec.name) for spec in CHECKS]
    assert len(names) == len(set(names))
