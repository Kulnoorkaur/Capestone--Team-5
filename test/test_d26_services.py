"""Byte-level characterization against D2.6 before service extraction."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

from app.chatbot.d25_adapter import D25AnswerAdapter
from app.chatbot.profile_io import ProfileImportError, dump_combined_profile
from app.deliverable_2.questionnaires.algorithm_change_control import LOCKED
from test_chatbot_combined_d24 import sample_backup

BASELINE = Path(__file__).with_name("fixtures") / "d26_service_baseline.json"
RUN_ID = "0b2d2bc4-6ddd-4ea4-8f69-d6d1793f5a31"


def input_cases():
    # This native fixture supplies all applicable node inputs. It deliberately
    # bypasses intake to characterize the engine on the same normalized shape
    # that the standalone app produces.
    profile = {
        "schema_version": "D2.6-V1",
        "product": {
            "PIP-001": "Fictional Imaging AI 1.0", "PIP-002": "Image quality review",
            "PIP-003": "Image review", "PIP-005": "Adults", "PIP-006": "CT",
            "PIP-012": "Adult patients", "PIP-020": "Standalone software",
            "PIP-021": "Image quality findings", "PIP-023": "Support review",
        },
        "ai_function": {
            "AIF-001": ["Medical images"], "AIF-004": "Image quality analysis",
            "AIF-006": ["Flag"], "AIF-010": "Inform review", "AIF-013": "Reviewer",
            "AIF-016": "Always", "AIF-017": "Yes", "AIF-018": "Advisory",
            "AIF-019": "Yes",
        },
        "algorithms": [{
            "record_name": "Fictional model",
            "answers": {field: {"value": value} for field, value in {
                "ACC-003": "Supervised learning", "ACC-008": LOCKED, "ACC-013": "No",
                "ACC-022": "Fictional change record", "ACC-025": "Yes",
                "ACC-028": ["Version history"],
            }.items()},
        }],
        "dataset_evidence": {
            "datasets": [{"DEP-001": {"dataset_name_version": "Fictional cohort 1.0"},
                          "DEP-007": "Adults", "DEP-014": "Held out"}],
            "ai_function_versions": [{"DEP-019-versions": "1.0", "DEP-020-metrics": "Sensitivity",
                                      "DEP-025-trigger": "No", "DEP-027": "Fictional report"}],
            "evidence_documents": [{"document_id": "FICTIONAL-001"}],
        },
        "risk_documentation": {
            "RCD-001": "Delayed review", "RCD-002": "Manual backup workflow", "CYB-001": "Yes",
            "CYB-003": "Fictional controls", "UID-001": "Manual", "DOC-001": "Fictional specification",
            "DOC-004": "Not yet submitted",
        },
        "integration": {
            "INT-001": ["Canada", "United States", "European Union"],
            "INT-002": "Fictional Canadian manufacturer", "INT-003": "Premarket",
            "INT-004": "Fictional pathway memo", "INT-005": "Fictional scope memo",
        },
    }
    yield "complete_multi_market", profile
    yield "incomplete", {
        "schema_version": "D2.6-V1", "product": {"PIP-001": "Fictional Imaging AI 1.0"},
        "ai_function": {}, "algorithms": [], "dataset_evidence": {}, "risk_documentation": {}, "integration": {},
    }
    unknown = deepcopy(profile)
    unknown["integration"] = {"INT-001": ["Unknown"], "INT-003": "Unknown", "INT-005": "Unknown: not reviewed"}
    yield "unknown_scope", unknown
    conflict = deepcopy(profile)
    conflict["algorithms"].append({
        "record_name": "Fictional model 2",
        "answers": {"ACC-008": {"value": LOCKED}, "ACC-013": {"value": "Yes"}},
    })
    yield "inconsistent_records", conflict
    yield "missing_source", deepcopy(profile)


def backup_bytes():
    bridge, algorithms, datasets = sample_backup()
    return dump_combined_profile(
        bridge, algorithms, dataset_evidence=datasets, risk_documentation=D25AnswerAdapter(),
    ).encode("utf-8")


def fingerprint(payload):
    if not isinstance(payload, str):
        payload = json.dumps(payload, ensure_ascii=True, separators=(",", ":"), default=str)
    return sha256(payload.encode("utf-8")).hexdigest()


@pytest.mark.parametrize("name,profile", list(input_cases()), ids=[name for name, _ in input_cases()])
def test_assessment_and_exports_match_pre_extraction_baseline(name, profile):
    from app.unified_platform.services.d26 import assessment_inputs_changed, assessment_service, prepare_snapshot, read_matrix
    from reference.catalog.source_catalog import load_source_catalog

    service = assessment_service()
    requirements, warnings, questions = read_matrix()
    if name == "missing_source":
        requirements["HC-CLS-01"]["Primary Source ID(s)"] = None
    original = deepcopy(profile)
    snapshot = prepare_snapshot(
        profile, lambda inputs: service.assess(inputs, requirements, warnings, questions), run_id=RUN_ID,
    )
    result = snapshot.result
    exports = service.build_exports(snapshot.profile, result, requirements, catalog=load_source_catalog())
    no_catalog = service.build_exports(snapshot.profile, result, requirements)
    actual = {
        "assessment": result, "frameworks": result["frameworks"], "issues": result["issue_log"],
        "metadata": exports.source_metadata, "crosswalk": service.crosswalk(requirements),
        "profile_json": exports.profile_json, "assessment_json": exports.assessment_json,
        "no_catalog_json": no_catalog.assessment_json, "dictionary_csv": exports.dictionary_csv,
        "crosswalk_csv": exports.crosswalk_csv,
        "manifest": exports.manifest_json(snapshot.run_id, software_version="1.0"),
    }
    assert {key: fingerprint(value) for key, value in actual.items()} == json.loads(BASELINE.read_text())["cases"][name]
    assert set(result["frameworks"]) == {"Health Canada", "FDA", "EU MDR", "EU AI Act"}
    assert profile == snapshot.profile == json.loads(exports.profile_json) == original
    assert not assessment_inputs_changed(snapshot.profile, profile)
    profile["integration"]["INT-002"] = "Revised fictional scope"
    assert assessment_inputs_changed(snapshot.profile, profile)
    assert snapshot.profile == original
    if name == "incomplete":
        assert not snapshot.profile["integration"]
        assert any(node["missing_fields"] for tree in result["frameworks"].values() for node in tree["nodes"])
    if name == "unknown_scope":
        assert snapshot.profile["integration"]["INT-001"] == ["Unknown"]


def test_profile_projection_and_invalid_input_match_baseline():
    from app.unified_platform.services.d26 import load_chatbot_import

    baseline = json.loads(BASELINE.read_text())
    projected = load_chatbot_import(backup_bytes())
    assert fingerprint(projected) == baseline["projection"]
    for name, raw in {"malformed": b"{", "invalid_option": b'{"PIP-006":"Unsupported"}'}.items():
        with pytest.raises(ProfileImportError) as error:
            load_chatbot_import(raw)
        assert str(error.value) == baseline[name]


def test_literal_trees_and_reference_parser_contract_are_unchanged():
    import ast

    from app.unified_platform.services.d26 import assessment_service
    from reference.audit.traceability import TREES, literal_nodes

    text = TREES.read_text()
    assignments = [
        node for node in ast.parse(text).body
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "TREES" for t in node.targets)
    ]
    assert len(assignments) == 1
    assert fingerprint(ast.get_source_segment(text, assignments[0])) == json.loads(BASELINE.read_text())["trees_source"]
    assert literal_nodes(TREES) == [
        (framework, node["rule_id"], node["requirement_ids"], node["gate_ids"])
        for framework, nodes in assessment_service().trees.items()
        for node in nodes
    ]


def test_fresh_process_can_assess_without_streamlit_presentation():
    import subprocess
    import sys

    script = """
from unittest.mock import patch
from app.unified_platform.services.d26 import assessment_service, read_matrix
with patch("streamlit.set_page_config", side_effect=AssertionError("UI called")), \\
     patch("streamlit.session_state", None):
    result = assessment_service().assess({}, *read_matrix())
    assert len(result["frameworks"]) == 4
"""
    subprocess.run([sys.executable, "-c", script], check=True, cwd=Path(__file__).resolve().parents[1])
