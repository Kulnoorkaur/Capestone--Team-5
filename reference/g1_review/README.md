# Phase 7B-2 reviewer-led Gate 1 contract

This directory contains a draft review contract and a shared stage-gate evidence schema. The validator reports structural or review-material gaps. It does not assess a manufacturer or calculate criterion or gate outcomes.

## Contract

`contract.v1.json` pins the original G1 specification and retains its criterion wording, evidence definitions, review triggers, remediation actions, and output IDs. Each row has exact confirmed profile paths, allowed profile-record roles, baseline and conditional evidence references, a reviewer confirmation prompt, missing and conflicting evidence instructions, and unresolved owner decisions.

`candidate_base_input` means a proposed input for review. The source specification does not approve mandatory fields per criterion. `conditional_when_active` follows the owner questionnaire bridge. `review_context` supports the cross-record consistency and documentation reviews. G1-E01–E07 are baseline document categories in the draft specification. A single controlled profile or document can cover several categories. G1-E08 and G1-E09 are selected by the reviewer where applicable. C08 and C09 review the applicable evidence collectively.

The D1.6 IDs are original candidate references. Per-criterion contextual links are derived from overlapping input paths on existing G1-tagged D2.6 nodes and the intersection of those nodes' requirements with the G1 candidate list. They are proposed review aids, not an approved regulatory mapping. For example, MDR-CLS-02 remains available as gate-wide candidate context while its D2.6 node is not tagged G1. A criterion with no overlapping node remains visible without a fabricated dependency.

## Shared evidence records

`evidence.schema.v1.json` supports three evidence origins with separate payloads. Manufacturer assertions retain a statement and its location. Supporting documents retain an ID, title, type, edition, document section, and uploaded/referenced status. Regulatory sources retain a requirement ID, source ID, and location. A recorded reviewer verification has an explicit status, reviewer identity or role, date, and findings. Reviewer criterion notes, missing/conflicting evidence, and reassessment requirements remain separate.

Product and software identity come from an independently selected assessment snapshot supplied to the validator. The caller must provide a product ID, product version, software version, and an inventory of manufacturer record IDs. Each record carries a profile role and its confirmed fields keyed by section-qualified paths. The validator never derives separate version identities from the combined `PIP-001` display field or from a document label.

A complete submitted record can still be unreviewed or conflicting. A structural check does not authenticate a reviewer or verify a document, source, or regulatory conclusion. The validator treats assertions and regulatory sources as context for review and flags cases lacking a linked product document. A conditional document request is supplied explicitly by the reviewer through `requested_conditional_evidence`. Policy choices still pending include the mandatory field subset, applicability of conditional documents, G1 ownership and review authority, criterion evidence sufficiency, context links, and progression precedence.

## Offline commands

Run from the repository root using the existing `jsonschema` dependency.

```sh
PYTHONDONTWRITEBYTECODE=1 python -m reference.g1_review.validation
PYTHONDONTWRITEBYTECODE=1 python -m unittest reference.g1_review.test_validation -q
```

The tests use fictional records only. The CLI checks the draft contract and writes findings to stdout.
