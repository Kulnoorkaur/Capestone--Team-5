# Identity and versioning

**Draft conventions. Owner approval required before persistent case storage or reviewer access.**

| Identifier | Current behavior | Proposed convention and reconciliation |
| --- | --- | --- |
| Manufacturer identity | The current flow has manufacturer-supplied facts and no authenticated organization binding. | Assign a stable organization ID through an approved enrollment process. Store the editable organization name separately. Link delegates to the organization and case explicitly. |
| Product identifier | The pilot asks for `product_id` and separate product/function record IDs. | Use an immutable product ID scoped to the manufacturer. Preserve a separate ID for each product/function record. Do not repurpose a display label or algorithm ID. |
| Product name | `PIP-001` combines the product name and version. Chat Buddy and D2.6 exports must agree on that text for the handoff. | Preserve the original text and capture a structured display name separately when an owner-approved identity envelope exists. Keep aliases in history. Do not split legacy text automatically. |
| Product version | The pilot requires explicit entry. | Use the accountable manufacturer's release identifier verbatim. Compare against a controlled release record and record who made the comparison. |
| Software identifier | The pilot requires a separate `software_id`. | Bind it to the product and manufacturer. Record whether the case covers one software item or has unresolved component scope. |
| Software version | The pilot requires explicit entry and compares it with the optional export-time declaration if present. | Use the exact assessed build or release identifier. Preserve its declaration source. A matching declaration does not verify the build. Algorithm versions remain distinct. |
| Assessment snapshot | The optional D2.6 manifest carries a run UUID and SHA-256 values for the two exports. Without the manifest, the pilot assigns a local preview reference. | Preserve run ID, provenance status, original fingerprints and input source selections. Decide whether unverified legacy pairs may enter formal review. The current unsigned manifest checks matching bytes and cannot distinguish byte-identical runs. |
| Gate 1 case | The pilot creates a draft assessment ID derived from the snapshot reference. There is no durable case registry. | Allocate a stable, opaque case ID under the manufacturer and product. Record each snapshot and explicit release identity on a case revision. |
| Evidence record | The draft schema distinguishes `evidence_id`, document ID/edition, and gate evidence definition IDs. | Give every submitted record an immutable ID. Preserve a stable document-family ID across editions and bind each evidence record to a specific edition and case revision. Do not assign a file the category identifier as its record ID. |

## Proposed reassessment handling

1. Export a new confirmed profile when manufacturer facts change. Keep the previous export and identify the change source.
2. Rerun D2.6 with the correct source selections and scope. Record the new assessment run and file hashes when a manifest is available.
3. Create a new Gate 1 revision under the same approved case scope, or open a new linked case if the approved scope changes. Preserve historical findings. Request fresh review on the new revision, including where a reviewer elects to reuse unchanged evidence.
4. If identity or versions disagree, flag the conflict and ask the manufacturer to reconcile it. Do not edit the source files or silently select a winner.

The prototype already preserves history on reassessment and does not carry a confirmation forward. The persistent case identifier, organization verification, normalization rules, and new-case versus new-revision boundary are pending decisions OD-05 and OD-06.
