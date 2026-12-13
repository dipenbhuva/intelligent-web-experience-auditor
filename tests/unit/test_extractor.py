from tests.conftest import ORIGIN, snapshot_of
from web_auditor.extractor import clean, extract_facts


def test_document_metadata(home_page, about_page):
    home, about = home_page.facts, about_page.facts
    assert home.title == "Northwind"
    assert home.lang is None and about.lang == "en"
    assert home.meta_description is None
    assert about.canonical == "https://northwind.test/about"
    assert about.robots_meta == "noindex, follow"
    assert home.open_graph == {"og:title": "Northwind Roasters"}
    assert "user-scalable=no" in home.viewport


def test_json_ld_types_are_collected_from_nested_graph(home_page):
    assert home_page.facts.json_ld_types == ["Organization", "Thing", "WebSite"]


def test_invalid_json_ld_is_reported_not_raised():
    html = '<html><head><script type="application/ld+json">{not json</script></head></html>'
    facts = extract_facts(snapshot_of("index.html", f"{ORIGIN}/", html=html))
    assert facts.json_ld_types == ["(invalid JSON-LD)"]


def test_images_distinguish_missing_alt_from_decorative_alt(home_page):
    by_src = {image.src: image for image in home_page.facts.images}
    assert by_src["/img/cup.jpg"].alt is None  # missing: a failure
    assert by_src["/img/beans.jpg"].alt == ""  # decorative: fine
    assert by_src["/img/roaster.jpg"].has_dimensions and not by_src["/img/cup.jpg"].has_dimensions
    assert by_src["/img/bag.jpg"].lazy


def test_scripts_blocking_and_third_party(home_page):
    external = {script.src: script for script in home_page.facts.scripts if script.src}
    assert external["/js/vendor.js"].blocking and not external["/js/vendor.js"].third_party
    assert external["https://cdn.example-analytics.test/tag.js"].third_party
    assert not external["/js/app.js"].blocking  # defer
    inline = [script for script in home_page.facts.scripts if script.src is None]
    assert len(inline) == 1 and inline[0].inline_bytes > 0  # JSON-LD is data, not counted as a script


def test_links_are_absolute_and_classified(home_page):
    links = {link.href: link for link in home_page.facts.links}
    assert links[f"{ORIGIN}/about"].internal
    assert not links["https://social.example.test/northwind"].internal
    assert not any(href.startswith("mailto:") for href in links)


def test_form_labels_resolve_even_when_label_follows_input(home_page):
    fields = {field.name: field for field in home_page.facts.fields}
    assert set(fields) == {"email", "first_name", "city"}  # hidden and submit inputs are not fields
    assert not fields["email"].labelled  # a placeholder is not a label
    assert fields["first_name"].labelled  # <label for> appears after the input
    assert fields["city"].labelled  # wrapped in <label>


def test_unnamed_controls(home_page):
    unnamed = home_page.facts.unnamed_controls
    assert len(unnamed) == 2  # logo link with alt-less image, icon-only button
    assert any("logo.png" in snippet for snippet in unnamed)
    assert not any("Open cart" in snippet for snippet in unnamed)


def test_headings_in_document_order(home_page):
    assert [(h.level, h.text[:6]) for h in home_page.facts.headings] == [(2, "Coffee"), (4, "Why pe")]


def test_visible_text_excludes_scripts_and_collapses_whitespace(home_page):
    text = home_page.facts.text
    assert "must not appear in visible text" not in text
    assert "every Tuesday" in text  # the source has three spaces here
    assert home_page.facts.word_count == len(text.split())


def test_unknown_custom_elements_do_not_break_extraction(home_page):
    assert "A custom element that must not break extraction" in home_page.facts.text


def test_malformed_html_still_yields_facts():
    html = "<html><head><title>Broken</title><body><h1>Unclosed<p>text<img src=a.png><a href=/x>go"
    facts = extract_facts(snapshot_of("index.html", f"{ORIGIN}/", html=html))
    assert facts.title == "Broken" and facts.images[0].alt is None and facts.links[0].href.endswith("/x")


def test_deeply_nested_json_ld_is_reported_not_raised():
    bomb = "[" * 100_000 + "]" * 100_000
    html = f'<html><head><script type="application/ld+json">{bomb}</script></head></html>'
    facts = extract_facts(snapshot_of("index.html", f"{ORIGIN}/", html=html))
    assert facts.json_ld_types == ["(invalid JSON-LD)"]


def test_icon_only_anchor_needs_a_name_even_when_it_goes_nowhere():
    html = '<a href="#"><svg></svg></a><a href="JavaScript:void(0)">Menu</a><a><svg></svg></a>'
    facts = extract_facts(snapshot_of("index.html", f"{ORIGIN}/", html=html))
    assert facts.unnamed_controls == ['<a href="#"><svg></svg></a>']
    assert facts.links == []  # neither is a page we could follow


def test_clean():
    assert clean("  a \n\t b  ") == "a b"
    assert clean(None) == ""
