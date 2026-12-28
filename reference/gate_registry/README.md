# Phase 7B-1 offline gate specification registry

From the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m reference.gate_registry.registry --format registry
PYTHONDONTWRITEBYTECODE=1 python -m reference.gate_registry.registry --format findings
PYTHONDONTWRITEBYTECODE=1 python -m unittest reference.gate_registry.test_registry -q
```

The schema version is recorded in `documents.v1.json`. Its nine SHA-256 values pin the original DOCX files. The reader uses the standard library to extract ordered Word paragraphs and table cells. It emits JSON to stdout and does not rewrite a document. A hash mismatch stops extraction. Validation exits nonzero for structural errors. Review findings remain visible without changing the draft status.

The registry separates explicit document IDs and their cells, verbatim section text, cited identifiers, proposed cross-gate relationships, unresolved mappings, and owner-approved rules. The last category is empty. G2 defines its outputs in prose and a table without numbered output IDs. The registry preserves those rows without inventing IDs. Exact input ranges such as `PIP-001–PIP-006` are expanded. Shorthand, role descriptions, and conditional applicability remain in the original table text for owner review. References elsewhere in the document may be supporting context. Presence in a reference list does not establish a required questionnaire field or an executable gate rule.

Validation reads the D1.6 workbook and parses the existing literal D2.6 trees without executing Streamlit. It uses the current questionnaire bridge and adapters' owner metadata, distinguishes D2.4 section IDs from writable paths, and identifies proposed integration fields separately. It checks the proposed relationship graph for valid references and cycles in progression only. Supporting evidence and reassessment links do not become prerequisites. Framework associations use the source matrix and node framework with the identifier prefixes. These checks do not approve the legal applicability of a requirement or verify the authority or currency of a source.

## Gate 1 reviewer contract

`g1-pilot.v1.json` proposes field paths into the integrated `product` and `ai_function` sections. It associates the explicit G1 criteria with their evidence IDs. Source IDs, review triggers, remediation actions, and output fields remain in the corresponding extracted source sections. Conditions for proposed follow-up paths are checked against the owner bridge. Activation is separate from evidence sufficiency and from criterion applicability. Other gates retain conditional text for later criterion-level review.

The pilot is a draft crosswalk. It leaves material contradictions and evidence sufficiency for reviewer assessment and records open owner decisions. No manufacturer record is assessed and no gate outcome is calculated.
