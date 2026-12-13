"""Turn raw HTML into PageFacts. Pure and deterministic: same HTML in, same facts out.

The document is walked once; each tag is handed to the collector method named after it
(`_on_img`, `_on_a`, ...), so extraction is O(n) in the number of elements, not O(n x checks).
No JavaScript is executed: this is the HTML the server sent, not the rendered DOM.
"""

import json
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, CData, NavigableString, PageElement, Tag

from web_auditor.models import FormField, Heading, Image, Link, PageFacts, PageSnapshot, Script

SNIPPET_LIMIT = 240
NON_CONTENT_TAGS = ("script", "style", "noscript", "template", "svg")
NON_NAVIGATING_HREFS = ("#", "mailto:", "tel:", "javascript:")
UNLABELLED_INPUT_TYPES = frozenset({"hidden", "submit", "button", "reset", "image"})
_WHITESPACE = re.compile(r"\s+")
# The string classes get_text() counts as text: not comments, doctypes or script/style/template bodies.
_TEXT_TYPES = frozenset({NavigableString, CData})


def extract_facts(snapshot: PageSnapshot) -> PageFacts:
    soup = BeautifulSoup(snapshot.html, "lxml")
    collector = _Collector(snapshot.url)
    for tag in soup.find_all(True):
        handler = getattr(collector, f"_on_{tag.name}", None)
        if handler:
            handler(tag)
    facts = collector.finish()
    facts.text = clean(_visible_text(soup))
    facts.word_count = len(facts.text.split())
    return facts


def _visible_text(soup: BeautifulSoup) -> str:
    """What `get_text(" ")` returns once every NON_CONTENT_TAGS subtree is gone, without removing them.

    Removing a node makes BeautifulSoup search its parent's child list, so stripping k such tags
    from a parent with m children is O(k x m). Stepping over them during one walk is O(n).
    """
    parts: list[str] = []
    node = soup.contents[0] if soup.contents else None
    while node is not None:
        if isinstance(node, Tag):
            if node.name in NON_CONTENT_TAGS:
                node = _after_subtree(node)
                continue
        elif type(node) in _TEXT_TYPES:
            parts.append(node)
        node = node.next_element
    return " ".join(parts)


def _after_subtree(node: PageElement) -> PageElement | None:
    """The next node in document order that is not inside `node`."""
    while node is not None and node.next_sibling is None:
        node = node.parent
    return node.next_sibling if node is not None else None


def clean(text: str | None) -> str:
    return _WHITESPACE.sub(" ", text or "").strip()


def snippet_of(tag: Tag) -> str:
    source = clean(str(tag))
    return source if len(source) <= SNIPPET_LIMIT else source[: SNIPPET_LIMIT - 1] + "…"


def _attr(tag: Tag, name: str) -> str | None:
    value = tag.get(name)
    if isinstance(value, list):  # multi-valued attributes such as rel/class
        value = " ".join(value)
    return value.strip() if isinstance(value, str) else None


def _has_accessible_name(tag: Tag) -> bool:
    if clean(tag.get_text()) or _attr(tag, "aria-label") or _attr(tag, "aria-labelledby") or _attr(tag, "title"):
        return True
    return any(_attr(img, "alt") for img in tag.find_all("img")) or tag.find("title") is not None


class _Collector:
    def __init__(self, page_url: str) -> None:
        self.url = page_url
        self.host = (urlsplit(page_url).hostname or "").lower()
        self.facts = PageFacts(url=page_url)
        self._label_targets: set[str] = set()
        self._pending_fields: list[tuple[FormField, str | None]] = []  # (field, element id)

    # ---- document metadata -------------------------------------------------

    def _on_html(self, tag: Tag) -> None:
        self.facts.lang = _attr(tag, "lang")

    def _on_title(self, tag: Tag) -> None:
        if self.facts.title is None and tag.find_parent("svg") is None:
            self.facts.title = clean(tag.get_text())

    def _on_meta(self, tag: Tag) -> None:
        content = _attr(tag, "content")
        if content is None:
            return
        name = (_attr(tag, "name") or "").lower()
        prop = (_attr(tag, "property") or "").lower()
        if name == "description":
            self.facts.meta_description = content
        elif name == "robots":
            self.facts.robots_meta = content
        elif name == "viewport":
            self.facts.viewport = content
        elif prop.startswith("og:"):
            self.facts.open_graph[prop] = content

    def _on_link(self, tag: Tag) -> None:
        rel = (_attr(tag, "rel") or "").lower().split()
        if "canonical" in rel:
            self.facts.canonical = _attr(tag, "href")
        elif "stylesheet" in rel:
            self.facts.stylesheets += 1

    def _on_style(self, tag: Tag) -> None:
        self.facts.inline_style_bytes += len(tag.get_text().encode())

    def _on_script(self, tag: Tag) -> None:
        kind = (_attr(tag, "type") or "").lower()
        if kind == "application/ld+json":
            self.facts.json_ld_types.extend(_json_ld_types(tag.get_text()))
            return
        src = _attr(tag, "src")
        in_head = tag.find_parent("head") is not None
        if src is None:
            self.facts.scripts.append(Script(src=None, in_head=in_head, blocking=False, third_party=False,
                                             inline_bytes=len(tag.get_text().encode())))  # fmt: skip
            return
        deferred = tag.has_attr("async") or tag.has_attr("defer") or kind == "module"
        src_host = (urlsplit(urljoin(self.url, src)).hostname or "").lower()
        self.facts.scripts.append(
            Script(src=src, in_head=in_head, blocking=in_head and not deferred, third_party=src_host != self.host)
        )

    # ---- content -----------------------------------------------------------

    def _collect_heading(self, tag: Tag) -> None:
        self.facts.headings.append(Heading(level=int(tag.name[1]), text=clean(tag.get_text())))

    _on_h1 = _on_h2 = _on_h3 = _on_h4 = _on_h5 = _on_h6 = _collect_heading

    def _on_img(self, tag: Tag) -> None:
        self.facts.images.append(
            Image(
                src=_attr(tag, "src") or _attr(tag, "data-src") or "",
                alt=_attr(tag, "alt"),
                has_dimensions=tag.has_attr("width") and tag.has_attr("height"),
                lazy=(_attr(tag, "loading") or "").lower() == "lazy",
                snippet=snippet_of(tag),
            )
        )

    def _on_a(self, tag: Tag) -> None:
        href = _attr(tag, "href")
        if not href:
            return  # an <a> without href is not focusable and not a link
        # Any anchor with an href is a control, so it needs a name even when it goes nowhere we follow.
        if not _has_accessible_name(tag):
            self.facts.unnamed_controls.append(snippet_of(tag))
        if href.lower().startswith(NON_NAVIGATING_HREFS):
            return
        absolute = urljoin(self.url, href)
        target_host = (urlsplit(absolute).hostname or "").lower()
        self.facts.links.append(Link(href=absolute, text=clean(tag.get_text()), internal=target_host == self.host))

    def _on_button(self, tag: Tag) -> None:
        if not _has_accessible_name(tag):
            self.facts.unnamed_controls.append(snippet_of(tag))

    # ---- forms -------------------------------------------------------------

    def _on_label(self, tag: Tag) -> None:
        target = _attr(tag, "for")
        if target:
            self._label_targets.add(target)

    def _collect_form_field(self, tag: Tag) -> None:
        kind = (_attr(tag, "type") or "text").lower() if tag.name == "input" else tag.name
        if kind in UNLABELLED_INPUT_TYPES:
            return
        labelled = (
            bool(_attr(tag, "aria-label") or _attr(tag, "aria-labelledby") or _attr(tag, "title"))
            or tag.find_parent("label") is not None
        )
        field = FormField(kind=kind, name=_attr(tag, "name") or "", labelled=labelled, snippet=snippet_of(tag))
        self._pending_fields.append((field, _attr(tag, "id")))

    _on_input = _on_select = _on_textarea = _collect_form_field

    # ---- wrap up -----------------------------------------------------------

    def finish(self) -> PageFacts:
        # <label for> can appear after its input, so association is resolved once the walk is done.
        for field, element_id in self._pending_fields:
            if not field.labelled and element_id in self._label_targets:
                field.labelled = True
            self.facts.fields.append(field)
        return self.facts


def _json_ld_types(raw: str) -> list[str]:
    try:
        data = json.loads(raw)
    except (ValueError, RecursionError):  # malformed, or nested deeply enough to exhaust the parser
        return ["(invalid JSON-LD)"]
    types: list[str] = []
    stack = [data]
    while stack:  # iterative walk: nested @graph structures cannot blow the recursion limit
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        elif isinstance(node, dict):
            declared = node.get("@type")
            if isinstance(declared, str):
                types.append(declared)
            elif isinstance(declared, list):
                types.extend(t for t in declared if isinstance(t, str))
            stack.extend(node.get("@graph", []) if isinstance(node.get("@graph"), list) else [])
    return sorted(set(types))
