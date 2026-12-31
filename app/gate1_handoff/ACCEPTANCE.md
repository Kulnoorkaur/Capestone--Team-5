# Phase 7D-2 acceptance

## Fictional case and method

The test creates a valid v3 backup for Fictional Imaging AI 1.0 using the existing confirmed-profile serializer, including a fictional controlled-profile document reference. Profile creation is fixture/API coverage. No Gemini conversation was part of this run.

Streamlit AppTest uploads the backup to D2.6, explicitly accepts it, enters the five scope inputs, acknowledges the product/version context, and evaluates all four frameworks. The scope responses retain uncertainty about the regulatory classification and Article 6 analysis. AppTest captures the actual two JSON download payloads and the optional manifest, and checks that enabling the manifest leaves all four existing downloads and the assessment results unchanged. A scope edit hides the stale downloads. A second evaluation produces a new run ID.

In a separate AppTest session, the pilot receives the exact v3 and D2.6 files. The test enters the product, software, and record identifiers and versions, confirms the declaration, and previews all nine criteria. It captures the actual draft download payload and validates its schema/version marker and content. AppTest observes downloads at the Streamlit boundary without a browser file transfer.

## Package checks

The emitted draft preserves all three source JSON objects, their checksums and the manifest checksum, the D2.6 run ID, explicit identity, all four frameworks, all nine criteria, and the expected intended-use evidence request. The fictional document reference remains in the confirmed data and creates no linked or verified Gate 1 evidence. The draft has no gate outcome or reviewer confirmations. API checks cover deterministic serialization and retention of a reviewer-required criterion state for conflicting facts.

## Negative coverage

- **UI:** Missing acknowledgment blocks generation. Editing the assessment upload removes the download and shows a manifest mismatch. Editing active D2.6 scope removes stale downloads.
- **API with real UI exports:** Wrong product, differing recorded product version, missing explicit versions, conflicting declared software version, altered bytes, mixed runs, invalid manifest, invalid framework/node IDs, malformed JSON, and unknown evidence requests are rejected. A missing manifest permits an explicitly unverified draft preview, which supports legacy exports.

## Defect and remaining limits

The initial implementation had no export-time baseline for comparing a pilot software version. The two original D2.6 outputs have no standalone software version field. The optional companion manifest now carries a software version when explicitly declared at export. The pilot blocks a conflicting value. An absent version declaration still cannot support an independent version comparison.

The manifest is unsigned. It binds distinct file bytes to the supplied manifest; byte-identical exports from different evaluations cannot be distinguished. The combined product name/version field and explicit identifiers still require owner review. Approvals are needed for Gate 1 field mappings, evidence sufficiency, reviewer roles, and handling of document access and retention before reviewer workflow development.

## Results

PASS. The final focused handoff suite passed 13 tests. The existing Chat Buddy persistence, D2.6, traceability, source catalog, registry, and Gate 1 suites passed 89 tests and 120 subtests. The initial combined run had a test fixture error after reevaluation because the fixture did not re-enable the optional manifest checkbox. The corrected handoff fixture passed on rerun. No live Gemini calls were made.
