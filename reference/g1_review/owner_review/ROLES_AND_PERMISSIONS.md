# Proposed Gate 1 roles and permissions

**Draft only. No authentication, authorization, or role assignment is implemented by this package.** The existing prototype records a supplied reviewer identity or role for explicit test/API events. It does not authenticate that identity.

| Role | View cases | Upload evidence | Request clarification | Record findings | Revise submissions | Export reports |
| --- | --- | --- | --- | --- | --- | --- |
| Manufacturer delegate | Own organization's assigned cases and released findings | Submit allowed supporting materials for assigned cases | Respond and ask about a request | Record assertions and responses | Submit new revisions and replacement links | Own submissions and released reports |
| Internal project administrator | Case routing and access metadata by default; evidence access only if assigned and logged | Assist intake under documented delegation | Route requests and chase missing responses | Record administrative events; domain findings require separate reviewer assignment | Return cases for revision; cannot edit manufacturer facts | Export audit metadata and approved case packages where authorized |
| Regulatory reviewer | Assigned cases and framework-specific context | Attach versioned source references or scoped reviewer material | Request scope, traceability or evidence clarifications | Record regulatory review findings within assignment | Request changes and add review amendments; cannot amend submissions | Assigned review drafts and authorized release packages |
| Clinical reviewer | Assigned clinical portions and necessary supporting material | Attach clinical review material with provenance | Request clarification of users, population, settings, workflow, intended use or oversight | Record clinical findings | Amend own findings with history or request manufacturer changes | Assigned clinical findings under release policy |
| Technical reviewer | Assigned technical portions and necessary supporting material | Attach technical review material with provenance | Request details about versions, inputs, outputs, interfaces or controls | Record technical findings | Amend own findings with history or request manufacturer changes | Assigned technical findings under release policy |

## Approval questions

- Confirm who grants and revokes assignments, delegates access during absences, and reviews exceptional access.
- Decide who coordinates conflicting findings, who may release a draft to the manufacturer, and whether two reviewers are required for some findings.
- Approve separation of submitter and verifier, conflict-of-interest handling, and which reviewer notes are released. Under this proposal, each role's access is case-scoped and auditable. Administrators do not gain substantive reviewer authority by default.

Decisions OD-01 and OD-07 must be resolved before a reviewer workspace is built.
