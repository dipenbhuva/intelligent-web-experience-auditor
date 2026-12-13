from web_auditor.checks import run_checks
from web_auditor.grounding import GroundingContext, find_problems, normalize
from web_auditor.models import FindingDraft


def draft(**overrides) -> FindingDraft:
    base = dict(title="t", severity="low", basis="observed", evidence_ids=["p1.seo.title"], observation="o",
                impact="i", recommendation="r", verification="v", effort="low", confidence=0.5)  # fmt: skip
    return FindingDraft(**{**base, **overrides})


def context(home_page) -> GroundingContext:
    return GroundingContext.build(run_checks([home_page]), [home_page.facts])


def test_normalize_folds_case_whitespace_and_typographic_quotes():
    assert normalize("  “Wakes   up”\n the World — now ") == '"wakes up" the world - now'


def test_grounded_draft_has_no_problems(home_page):
    assert find_problems([draft()], context(home_page)) == []


def test_unknown_evidence_id_is_reported(home_page):
    problems = find_problems([draft(evidence_ids=["p1.seo.title", "p1.seo.made-up"])], context(home_page))
    assert len(problems) == 1 and "p1.seo.made-up" in problems[0]


def test_quote_must_exist_on_the_site(home_page):
    ctx = context(home_page)
    # Straight quotes, different case and spacing than the source: still the same words.
    assert find_problems([draft(quote='coffee that "wakes up" the  NEIGHBOURHOOD')], ctx) == []
    problems = find_problems([draft(quote="Award-winning coffee since 1902")], ctx)
    assert len(problems) == 1 and "not on the site" in problems[0]


def test_quote_may_come_from_an_evidence_snippet(home_page):
    assert find_problems([draft(quote="/js/vendor.js")], context(home_page)) == []


def test_each_problem_is_reported_separately(home_page):
    drafts = [draft(evidence_ids=["nope"], quote="not there at all"), draft()]
    assert len(find_problems(drafts, context(home_page))) == 2
