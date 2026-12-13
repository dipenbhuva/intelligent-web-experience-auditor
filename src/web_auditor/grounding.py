"""Grounding: a model's finding only reaches the report if the site actually backs it.

Two mechanical tests, both pure functions:
1. every cited evidence id exists in the catalog built by `checks.py`;
2. any `quote` appears, whitespace- and case-insensitively, in text we really fetched.

A draft that fails is sent back to the model with the reason (see `agents.py`). The model never
gets to grade its own grounding.
"""

from dataclasses import dataclass, field

from web_auditor.models import Evidence, FindingDraft, PageFacts

_TYPOGRAPHIC = {"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-", " ": " "}


def normalize(text: str) -> str:
    # One C-level replace per character and a split/join, instead of translate() and a regex: same
    # result, but translate() does a dict lookup per character once the text is not pure ASCII.
    for fancy, plain in _TYPOGRAPHIC.items():
        text = text.replace(fancy, plain)
    return " ".join(text.split()).lower()  # split() drops the same characters `\s+` matches


@dataclass
class GroundingContext:
    """What a specialist is allowed to cite. Passed to the agent as its dependencies."""

    evidence_ids: frozenset[str]  # set membership: O(1) per cited id
    corpus: str  # normalized text of everything fetched, for quote checks
    rejections: list[str] = field(default_factory=list)  # filled by the validator, read for telemetry

    @classmethod
    def build(cls, evidence: list[Evidence], pages: list[PageFacts]) -> "GroundingContext":
        parts: list[str] = []
        for page in pages:
            parts.extend(filter(None, (page.title, page.meta_description, page.text)))
        parts.extend(item.snippet for item in evidence if item.snippet)
        return cls(frozenset(item.id for item in evidence), normalize(" \n ".join(parts)))


def find_problems(drafts: list[FindingDraft], context: GroundingContext) -> list[str]:
    """Return one human-readable problem per ungrounded claim; an empty list means grounded."""
    problems: list[str] = []
    for index, draft in enumerate(drafts, start=1):
        unknown = [eid for eid in draft.evidence_ids if eid not in context.evidence_ids]
        if unknown:
            problems.append(f"Finding {index} ({draft.title!r}) cites evidence ids that do not exist: {unknown}.")
        if draft.quote and normalize(draft.quote) not in context.corpus:
            problems.append(
                f"Finding {index} ({draft.title!r}) has a quote that is not on the site: {draft.quote[:120]!r}."
            )
    return problems
