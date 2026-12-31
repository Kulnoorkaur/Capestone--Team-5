# D2.6 assessment services

Phase 7G-1 makes the existing D2.6 workflow callable from Python without starting a Streamlit app or using its session state. The standalone app still owns its form controls, manual/imported source selections, acceptance, acknowledgment, stale-download notice, and export labels.

## API

Import from `app.unified_platform.services.d26`.

| API | Contract |
| --- | --- |
| `load_chatbot_import(raw)` | Accepts a Chat Buddy JSON backup as text or bytes. Uses the existing shared loaders for legacy and combined formats, with field-specific `ProfileImportError` on rejected inputs. Returns the existing assessment preview projection, including native algorithm, D2.4 and D2.5 records when included. Missing sections are not fabricated. The D2.4 findings are preview context, separate from the assessment profile. |
| `read_matrix(matrix_path=DEFAULT_MATRIX_PATH)` | Returns the existing D1.6 requirement mapping, matrix warnings and unresolved-question rows. The default uses the pinned repository path. Existing missing-file/header warnings are preserved. Underlying workbook read errors still propagate. |
| `assessment_service()` | Returns the service bound to the canonical trees, field labels and disclaimer. It imports the guarded standalone module to access those definitions. Importing the service or obtaining the default instance renders no widgets, reads no session state, and makes no model calls. Existing questionnaire dependencies still include Streamlit. |
| `service.assess(profile, requirements, matrix_warnings, matrix_questions)` | Accepts the existing native D2.6 profile mapping: `schema_version`, `product`, `ai_function`, `algorithms`, `dataset_evidence`, `risk_documentation`, and `integration`. Returns the existing `D2.6-V1` result, four isolated framework trees, issue log and matrix context. Required-field gaps and uncertainty remain visible. The engine expects owner-validated or UI-normalized structures and does not add a generalized JSON validator for arbitrary assessment inputs. |
| `prepare_snapshot(profile, evaluate, *, run_id=None)` | Deep-copies active inputs, calls the supplied evaluator once and returns an `AssessmentSnapshot` with profile, result and run ID. By default it assigns a new UUID after evaluation. Tests can supply a fixed run ID. A failure propagates without publishing a snapshot. Callers should treat the returned nested mappings as read-only and retain the profile and result together. |
| `assessment_inputs_changed(assessed_profile, active_profile)` | Uses the same structural comparison as the standalone UI. The caller separately tracks import/source-change events, including source changes whose resulting input values are equal. |
| `service.data_dictionary()`, `service.crosswalk(requirements)` | Return the existing dictionary and crosswalk rows, retaining evidence-only/gate-linked requirements and proposed scope labels. |
| `service.build_exports(profile, result, requirements, *, catalog=None)` | Returns the two existing JSON strings, the two existing CSV strings, and source metadata for display. A supplied catalog adds source metadata to the exported result after assessment. If catalog loading fails, callers can report the advisory and build the original exports without it. The standalone app preserves its existing fallback. |
| `exports.manifest_json(run_id, *, software_version=None)` | Uses the existing manifest builder to hash the exact UTF-8 bytes of both JSON exports. The caller passes the run ID from the evaluated snapshot and may supply the software version declaration. Do not use it to claim a shared origin for independently sourced files. |

### Offline usage

```python
from app.unified_platform.services.d26 import assessment_service, prepare_snapshot, read_matrix
from reference.catalog.source_catalog import load_source_catalog

service = assessment_service()
requirements, warnings, questions = read_matrix()
# active_profile is the caller's validated, explicitly accepted D2.6 input.
snapshot = prepare_snapshot(
    active_profile,
    lambda inputs: service.assess(inputs, requirements, warnings, questions),
)
exports = service.build_exports(
    snapshot.profile, snapshot.result, requirements, catalog=load_source_catalog(),
)
manifest = exports.manifest_json(snapshot.run_id)
```

## Compatibility and limits

The literal `TREES` assignment remains unchanged at `app/deliverable_2/integration/run_integrated_profile.py`. The consumers of `literal_nodes()` are the [traceability audit](../../../reference/audit/traceability.py), [gate registry](../../../reference/gate_registry/registry.py), [Gate 1 contract validator](../../../reference/g1_review/validation.py), [Gate 1 prototype](../../../reference/g1_prototype/workflow.py), [Gate 1 handoff validator](../../gate1_handoff/contract.py), and [research passage builder](../../../reference/research/passages.py), plus their tests. They continue to read that file without importing the UI. The standalone UI is behind a `main()` guard and its `assess()` forwarding function preserves the existing instrumentation entry point. AppTests still exercise the standalone path.

The assessment and output code is shared. Source enrichment does not change branches or issues. JSON retains the previous indentation, ordering, and `default=str` behavior. CSV uses the existing field order and line endings. No output schema, field ID, questionnaire, or manifest version changes.

The service does not choose manual versus imported inputs, auto-confirm scope, enforce manufacturer acknowledgment, store cases, or determine regulatory or gate readiness. A manifest is an unsigned binding to the supplied bytes, and structural comparison does not track changes to external assets. A future Chat Buddy orchestrator will own confirmation, selected-source revisions, stale actions, and conversational scope before calling this service.

## Characterization

`test/fixtures/d26_service_baseline.json` records SHA-256 fingerprints from the original UI module's functions at baseline `d1aba44874fd9af82338de7c590482f9da1aea09`, before extraction. Fixtures cover populated native inputs with multiple markets, incomplete inputs, unknown scope, differing algorithms, and missing source evidence. They cover full results, framework branches, issues, crosswalks, source metadata, both JSON and CSV payloads, literal tree text, and manifest bytes with a fixed run UUID. No assessment output fields are omitted or sorted for parity comparison. The fixture also records the accepted v3 projection and original rejection messages for malformed JSON and an unsupported selection. Existing AppTests verify the live standalone call path independently.
