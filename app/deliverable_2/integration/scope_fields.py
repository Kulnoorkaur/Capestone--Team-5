"""Existing proposed D2.6 inputs shared by the standalone form and Chat Buddy."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ScopeField:
    id: str
    label: str
    kind: str
    options: tuple[str, ...] = ()
    placeholder: str = ""


SCOPE_FIELDS = (
    ScopeField("INT-001", "Which target markets?", "multiselect",
               ("Canada", "United States", "European Union", "Unknown")),
    ScopeField("INT-002", "Manufacturer/provider/deployer roles, locations, EU use", "text",
               placeholder="Facts and evidence, or Unknown: reason"),
    ScopeField("INT-003", "Product development/deployment stage", "select",
               ("Select an option", "Research only", "Validation/testing", "Premarket",
                "Marketed/clinical deployment", "Unknown")),
    ScopeField("INT-004", "FDA class/product-code/predicate and EU MDR class/NB evidence", "text",
               placeholder="Reviewer assessment/document ID, or Unknown: reason"),
    ScopeField("INT-005", "AI Act Art. 6(1) Annex I AND third-party-assessment analysis", "text",
               placeholder="Two-part test, reviewer, and evidence; or Unknown: reason"),
)
