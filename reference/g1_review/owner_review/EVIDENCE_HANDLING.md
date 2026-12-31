# Proposed evidence handling

**Draft policy. No file ingestion, storage, retention setting, or access control is established here.** Limit the next pilot to fictional material until the responsible stakeholders approve the operating policy.

| Topic | Proposal for approval |
| --- | --- |
| Intake and origin | Keep manufacturer assertions, uploaded documents, controlled references and regulatory sources distinct. Record who supplied each item, when, for which release/record, and its location. Use the existing evidence schema and preserve independent reviewer events separately. |
| Types | Start with PDF for controlled statements and workflow diagrams, plus controlled document references. Defer native Office files, archives, executable formats and direct URL fetching. Include a document ID, edition and page/section references even when a file is unavailable. |
| Size | Trial limit for review: 20 MiB per PDF and 100 MiB per case revision. These are proposed engineering defaults subject to deployment and reviewer needs, not existing limits. Log rejected submissions and offer an approved controlled reference for oversized items. |
| Validation and quarantine | Enforce allowed types and sizes server-side. Check file signatures, reject unsupported or encrypted uploads for the pilot, scan in a quarantine step, and separate originals from display copies. Process older formats only after a dedicated security review. |
| Identifiers and provenance | Assign an immutable evidence record ID and retain document family ID, edition, content digest if available, record and revision links, submitter and timestamps. Preserve the original controlled reference and capture the edition actually inspected. A hash supports integrity checking, not authenticity or sufficiency. |
| Manufacturer assertions | Preserve text and claimed reference as submitted. Mark referenced-only material as awaiting access and keep it distinct from a document the reviewer inspected. Never fabricate a missing document, edition or reference. |
| Verification | Start with unreviewed status. An assigned reviewer records the exact edition and location examined, method, finding, issues and action. Validate structural links before review. Inspect substantive support separately. Where a version or scope does not match, retain the record but ask for clarification or matching support. |
| Retention and removal | Define a retention period and disposal procedure before accepting real material. Approve the storage location, deletion authority, backup lifecycle, export policy, and handling of preservation requests. Avoid patient data in the pilot and route accidental sensitive uploads through the approved incident process. |
| Access and audit | Restrict case and evidence access to named delegates and assigned reviewers. Log receipt, viewing, exports, verification, replacement, access changes and approved deletion as applicable. Keep audit records protected and minimize unrelated personal data. |
| Replacement and supersession | Keep the prior record and link the successor with reason, submitter, time and affected criteria/revisions. Route a replacement through fresh verification. Do not overwrite old bytes, change a historical decision, or silently move a finding to the replacement. |

For conditional evidence, the reviewer would record the explicit request, affected criterion and rationale for `G1-E08` or `G1-E09`. Acceptable support, triggers and exception authority remain open in OD-02 and OD-03. Intake and retention decisions are OD-08. Audit and revision decisions are OD-06.
