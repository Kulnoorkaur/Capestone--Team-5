# Gate 1 owner-review package

**Review draft. All policy proposals require approval.** Intended audience: Gate 1 owner, engineering team, domain reviewers and supervising stakeholders. Use the [decision register](DECISION_REGISTER.md) to record dispositions separately from the prototype's fictional records.

| Review material | Use |
| --- | --- |
| [Criteria review](CRITERIA_REVIEW.md) | Check the nine source criteria, candidate fields, evidence categories and open questions. |
| [Identity and versioning](IDENTITY_AND_VERSIONING.md) | Agree how a review binds to the manufacturer, release, assessment and evidence. |
| [Roles and permissions](ROLES_AND_PERMISSIONS.md) | Assign responsibilities and resolve authority limits. |
| [Evidence handling](EVIDENCE_HANDLING.md) | Approve submission, verification, access, retention and replacement policies. |
| [Decision register](DECISION_REGISTER.md) | Assign owners, record decisions and resolve blockers in order. |
| [Fictional walkthrough](FICTIONAL_WALKTHROUGH.md) | Demonstrate the current handoff and rehearse the future reviewer conversation. |

## What exists today

- The [Gate 1 specification](../../stage_gates/Gate%201%20Product%20Definition%20and%20Intended%20UseConsolidated.docx) gives criterion wording, evidence categories, review triggers and remediation. The [registry](../../gate_registry/README.md) pins the source documents and distinguishes candidate mappings from approved rules.
- The [draft contract](../contract.v1.json) and [shared evidence schema](../evidence.schema.v1.json) define candidate field paths, conditional activation and evidence linkage. Exact mandatory subsets and reviewer sufficiency remain open.
- The [prototype API](../../g1_prototype/README.md) creates draft revisions, flags missing and conflicting material, and accepts explicit reviewer events in offline fixtures. It supplies no authenticated reviewer workspace.
- The [D2.6 application](../../../app/deliverable_2/integration/run_integrated_profile.py) exports the integrated profile and four framework decision trees as JSON, plus the field dictionary and traceability CSVs. The optional manifest records hashes for the two JSON files and an assessment run ID.
- The [handoff pilot](../../../app/gate1_handoff/README.md) validates uploads, checks the optional manifest, collects explicit identifiers and versions, and exports the nine-criterion draft request. The [acceptance report](../../../app/gate1_handoff/ACCEPTANCE.md) demonstrates these steps with fictional data. Submitted document references remain assertions. The pilot produces no gate determination.

## Review order

First appoint the accountable owner and agree on allowed outputs. Next resolve criterion inputs, evidence sufficiency, conditional triggers and framework context. Then approve release identity and revision binding, role boundaries and evidence handling. Close with a tabletop run of the fictional case and explicit approval of the next pilot scope.
