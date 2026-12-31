# Gate 1 handoff pilot

Run from the repository root with the existing Streamlit and openpyxl dependencies.

```sh
python -m streamlit run app/gate1_handoff/pilot.py
```

## Fictional walkthrough

1. In Chat Buddy, confirm a fictional product such as **Fictional Imaging AI 1.0** and download its v3 profile.
2. In D2.6, upload and accept that profile. Check the source selections, enter the scope facts you have, acknowledge product/version consistency, and evaluate.
3. Download the integrated profile JSON and the decision-tree JSON. Select **Include a Gate 1 handoff manifest**, optionally declare the assessed software version, and download the manifest from the same assessment. The four existing downloads keep their original contents.
4. In the pilot, upload the v3 backup, both D2.6 JSONs, and the optional manifest. Enter a product ID such as `fictional-ai`, product version `1.0`, software ID `fictional-software`, software version `1.0.4`, and distinct product and function record IDs. Check these fictional values against your records before previewing.
5. Review the nine criteria and download the draft request. Document references in the confirmed data remain assertions. Criterion confirmations and document review records are outside this pilot.

## JSON contract v1

| Field | Meaning |
| --- | --- |
| `schema`, `version`, `disclaimer` | `gate1-draft-evidence-request`, version 1, and the draft scope statement. |
| `identity` | Explicitly entered product and software IDs and versions, plus product and function record IDs. The `origin` is `explicit_handoff_input`. |
| `confirmed_profile`, `chat_buddy_profile_version` | The validated v3 backup and version. |
| `d26_profile`, `d26_assessment` | Original D2.6 JSON objects, including framework identifiers, node statuses, requirements, gate links, and any optional source metadata. |
| `source_sha256`, `provenance` | SHA-256 of each input file and the manifest match status. A matched manifest and its run identifier are retained. |
| `draft` | The existing prototype's fresh Gate 1 preview, with criteria, field gaps, missing evidence definition IDs, traceability, and proposed remediation. |

D2.6 assigns a run UUID when evaluating the active profile. The optional `d26-assessment-export-manifest` v1 binds that run ID to the exact bytes of its two JSON downloads. A whitespace edit changes the checksum. Mixed files with different bytes fail the check even if the product matches. Identical file bytes from different evaluations cannot be distinguished using the unchanged exports. The manifest is unsigned and provides an integrity check against the supplied manifest. A party able to replace both files and their manifest can recreate the binding.

When no manifest is supplied, the draft is explicitly unverified and has a local content-derived ID for reference. That ID provides no evidence of common origin. An invalid supplied manifest blocks the draft.

The pilot compares the confirmed and assessed `PIP-001` text because both legacy contracts store product name and version together. It does not derive either structured version from that text or treat an algorithm version as a software version. When the manifest carries an export-time software version declaration, the pilot blocks a conflicting handoff declaration. Without that field, a software version can be entered explicitly but cannot be cross-checked. These declarations remain subject to reviewer verification. The existing Gate 1 prototype reports supported same-record assertion conflicts independently of file integrity.

The draft remains a request package pending owner approval of the Gate 1 contract, identity conventions, reviewer roles, and evidence sufficiency.
