# Phase 7B-3 offline G1 reviewer prototype

`prepare_assessment()` loads a confirmed Chat Buddy v3 backup using the existing validator. Supply explicit product and software version identifiers, manufacturer product/function record IDs, and a D2.6 snapshot envelope with `id`, `profile` (the integrated-profile export), and `assessment` (the decision-tree export). The prototype keeps the validated D2.1–D2.5 backup, version fingerprints, criterion fields and evidence links, and the D2.6 snapshot reference. D2.3–D2.5 content remains upstream context for this G1-only contract. The G1 field map is a draft.

Chat Buddy v3 has one D2.2 map. With `additional_functions`, callers can supply separate, already confirmed D2.2 maps keyed by stable manufacturer record IDs. The prototype validates them with the same owner bridge. It neither merges different function records nor compares different functions for contradictions. The optional `assertions` input can capture structured competing values for a known confirmed record and field. The prototype also compares overlapping facts in the D2.6 snapshot and the primary profile. These checks flag exact same-record disagreements for human review and do not attempt semantic analysis of document text.

The existing evidence schema is applied before linkage. Invalid version or record links remain in the assessment evidence and validation findings, but do not satisfy a document request. Baseline document gaps and explicitly requested conditional evidence produce open remediation records. Unreviewed linked documents remain submitted material. Source register joins and snapshot pinpoint comparisons establish traceability only. Matching links remain candidate regulatory context; missing nodes, mismatched or missing source links, evidence conflicts, and explicit applicability questions can trigger the criterion workflow state `Manual review required`.

`record_review()` returns a copy with an explicit event. Supply the reviewer identity or role, criterion, linked evidence IDs, finding, timestamp with time zone, rationale, outstanding issues, and required remediation. Confirmation requires linked supporting documents and no unresolved blockers. Rejection and confirmation both require linked evidence. An explicit criterion action does not change the underlying document's review metadata. Reassessment through `previous` creates a new revision and archives the old profile, evidence, and criterion review history. It never carries a confirmation forward. A changed D2.6 snapshot must use a new snapshot ID.

## Fictional examples

The fixtures in `test_workflow.py` demonstrate these records:

| Criterion | Recorded evidence or gap | Workflow state |
| --- | --- | --- |
| G1-C01 | Fictional controlled profile rev A, linked to product 1.0/software 1.0.4 | Evidence submitted |
| G1-C01 after explicit review | Reviewer records the looked-up evidence ID, finding and rationale | Reviewer confirmed |
| G1-C02 without the intended-use document | G1-E02 is missing; a document request is open | Evidence missing |
| G1-C02 with a same-record purpose disagreement | Both assertions remain visible for reconciliation | Manual review required |

Run the offline tests from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m unittest reference.g1_prototype.test_workflow -q
```

This prototype exposes a Python workflow API and JSON-compatible records. It has no persistent database, reviewer authentication, production UI, or automated gate outcome. Owner approval is still needed for mandatory fields and evidence sufficiency, G1 ownership and role permissions, regulatory applicability, cross-gate progression, and any production integration.
