"""Session-only state and conservative extraction for proposed D2.6 scope."""

from dataclasses import dataclass, field
import os
import re

from app.deliverable_2.integration.scope_fields import SCOPE_FIELDS


FLAG = "CHAT_BUDDY_EXPERIMENTAL_D26_SCOPE"
MARKETS, ROLES, STAGE, PATHWAY, AI_ACT = (item.id for item in SCOPE_FIELDS)
FIELDS = {item.id: item for item in SCOPE_FIELDS}
MARKET_NAMES = {
    "canada": "Canada", "united states": "United States", "us": "United States",
    "u.s.": "United States", "u.s": "United States", "usa": "United States", "european union": "European Union",
    "eu": "European Union",
}
STAGE_NAMES = {
    **{option.casefold(): option for option in FIELDS[STAGE].options[1:]},
    "research": "Research only", "in validation": "Validation/testing", "testing": "Validation/testing",
    "pre-market": "Premarket", "on the market": "Marketed/clinical deployment",
}
UNKNOWN = re.compile(r"(?:unknown(?:\s*[:—-]\s*.+)?|not sure|unavailable|not available|i don['’]t know)", re.I)


def scope_enabled():
    return os.environ.get(FLAG) == "1"


def validate_scope_answer(field_id, value):
    """Match the standalone widget contract, excluding unanswered placeholders."""
    definition = FIELDS[field_id]
    if definition.kind == "multiselect":
        if (not isinstance(value, list) or not value
                or any(not isinstance(item, str) or item not in definition.options for item in value)
                or len(set(value)) != len(value)):
            raise ValueError("Choose one or more distinct market options.")
        return list(value)
    if definition.kind == "select":
        if value not in definition.options[1:]:
            raise ValueError("Choose a development or deployment stage.")
        return value
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Enter the information you can confirm, or explicitly record Unknown.")
    return value.strip()


def propose_from_text(field_id, text):
    """Extract only explicit categorical phrases or quote the submitted evidence."""
    if not text.strip():
        return None
    phrase = text.strip().rstrip(".!?").casefold()
    if UNKNOWN.fullmatch(phrase):
        if field_id == MARKETS:
            return ["Unknown"]
        if field_id == STAGE:
            return "Unknown"
        return text.strip() if phrase.startswith("unknown") else "Unknown"
    if field_id == MARKETS:
        phrase = re.sub(
            r"^(?:we (?:are targeting|target|intend to market in|plan to (?:launch|market) in)|our target markets are) ",
            "", phrase,
        )
        pieces = re.split(r"\s*,\s*(?:and\s+)?|\s+(?:and|&)\s+", phrase)
        if all(piece.removeprefix("the ") in MARKET_NAMES for piece in pieces):
            return list(dict.fromkeys(MARKET_NAMES[piece.removeprefix("the ")] for piece in pieces))
        return None
    if field_id == STAGE:
        phrase = re.sub(r"^(?:we are (?:currently )?|the product is (?:currently )?|our product is )", "", phrase)
        return STAGE_NAMES.get(phrase)
    # Text is a manufacturer assertion, not pathway evidence verified by Chat Buddy.
    return text.strip()


def applicable_fields(markets):
    """Filter the conversation by declared markets, not by legal applicability."""
    undecided = not markets or "Unknown" in markets
    base = (MARKETS, ROLES, STAGE)
    if undecided or "United States" in markets or "European Union" in markets:
        base += (PATHWAY,)
    if undecided or "European Union" in markets:
        base += (AI_ACT,)
    return base


@dataclass
class ScopeProposal:
    field_id: str
    value: str | list[str]
    source: str


@dataclass
class ScopeConversation:
    product_label: str | None
    confirmed: dict = field(default_factory=dict)
    rejected: list[ScopeProposal] = field(default_factory=list)
    transcript: list[tuple[str, str]] = field(default_factory=list)
    deferred: set[str] = field(default_factory=set)
    proposal: ScopeProposal | None = None
    editing: str | None = None
    revision: int = 0
    # Widget identity changes on non-committing actions as well as confirmations.
    turn: int = 0

    def active_fields(self):
        return applicable_fields(self.confirmed.get(MARKETS))

    def next_field(self):
        if self.editing is not None:
            return self.editing
        return next((key for key in self.active_fields()
                     if key not in self.confirmed and key not in self.deferred), None)

    def confirm(self, field_id, value):
        if field_id != self.next_field() or self.proposal is None or self.proposal.field_id != field_id:
            raise ValueError("Review a current scope proposal before confirming it.")
        value = validate_scope_answer(field_id, value)
        if field_id == MARKETS and set(value) != set(self.confirmed.get(MARKETS, [])):
            for dependent in (PATHWAY, AI_ACT):
                self.confirmed.pop(dependent, None)
                self.deferred.discard(dependent)
        self.confirmed[field_id] = value
        self.deferred.discard(field_id)
        self.proposal = None
        self.editing = None
        self.revision += 1
        self.turn += 1
