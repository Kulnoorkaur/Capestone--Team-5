"""Exercise the real D2.6 downloads and standalone offline Gate 1 pilot."""

from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from app.chatbot.profile_io import dump_combined_profile, load_combined_profile
from app.gate1_handoff.contract import build_draft, serialize, validate_uploads
from app.deliverable_2.integration.export_manifest import export_manifest
from reference.g1_prototype.test_workflow import FUNCTION, PRODUCT, backup

ROOT = Path(__file__).resolve().parents[1]
IDENTITY = {
    "product_id": "fictional-ai", "product_version": "1.0",
    "software_id": "fictional-software", "software_version": "1.0.4",
    "product_record_id": "fictional-product", "function_record_id": "fictional-function",
}


@pytest.fixture(scope="module")
def exports():
    confirmed = load_combined_profile(backup(PRODUCT, FUNCTION), allow_d24=True, allow_d25=True)
    adapter = confirmed.dataset_evidence
    document = adapter.create_record("document")
    adapter.save_answer(document, "title", "Fictional controlled profile reference")
    adapter.save_answer(document, "document_id", "FICTIONAL-SPEC-1")
    raw = dump_combined_profile(
        confirmed.bridge, confirmed.algorithms, dataset_evidence=adapter,
        risk_documentation=confirmed.risk_documentation,
    ).encode()
    app = AppTest.from_file(str(ROOT / "app/deliverable_2/integration/run_integrated_profile.py"),
                            default_timeout=30).run()
    app.file_uploader[0].set_value(("confirmed.json", raw, "application/json")).run()
    next(b for b in app.button if b.label == "Use this profile").click().run()
    next(c for c in app.checkbox if (c.key or "").startswith("d26-retained-inputs-ack-")).check().run()
    app.multiselect(key="d26-INT-001").set_value(["Canada", "United States", "European Union"])
    app.text_area(key="d26-INT-002").set_value("Fictional Canadian manufacturer and provider, including proposed EU use.")
    app.selectbox(key="d26-INT-003").select("Premarket")
    app.text_area(key="d26-INT-004").set_value("Unknown: no reviewer determination available.")
    app.text_area(key="d26-INT-005").set_value("Unknown: two-part test requires qualified review.")
    next(b for b in app.button if b.label == "Evaluate integrated profile").click().run()
    assert not app.exception
    original = app.session_state["d26-results"]

    def capture():
        with patch.object(st, "download_button", wraps=st.download_button) as download:
            app.run()
        assert not app.exception
        return {args[0]: args[1:] for args, _ in download.call_args_list}

    before = capture()
    next(c for c in app.checkbox if c.label == "Include a Gate 1 handoff manifest").check()
    app.run()
    next(w for w in app.text_input if w.label == "Declare assessed software version (optional)").set_value(
        IDENTITY["software_version"]
    )
    after = capture()
    assert len(before) == 4
    assert all(after[label] == download for label, download in before.items())
    assert app.session_state["d26-results"] == original
    profile = after["Download integrated profile (JSON)"][0].encode()
    assessment = after["Download four decision trees + issues (JSON)"][0].encode()
    manifest = after["Download assessment export manifest (JSON)"][0].encode()
    app.text_area(key="d26-INT-002").set_value("Changed scope").run()
    assert not app.get("download_button")
    next(b for b in app.button if b.label == "Evaluate integrated profile").click().run()
    next(c for c in app.checkbox if c.label == "Include a Gate 1 handoff manifest").check()
    second = capture()
    second_manifest = second["Download assessment export manifest (JSON)"][0].encode()
    assert json.loads(second_manifest)["assessment_run_id"] != json.loads(manifest)["assessment_run_id"]
    with pytest.raises(ValueError, match="mixed runs"):
        validate_uploads(raw, second["Download integrated profile (JSON)"][0].encode(), assessment, manifest)
    return raw, profile, assessment, manifest


def test_draft_is_deterministic_and_requests_evidence(exports):
    inputs = validate_uploads(*exports)
    assert inputs["provenance"]["status"] == "manifest_matched"
    draft = build_draft(inputs, IDENTITY)
    assert serialize(draft) == serialize(build_draft(inputs, IDENTITY))
    assert draft["confirmed_profile"] == json.loads(exports[0])
    assert draft["draft"]["snapshot_id"] == json.loads(exports[3])["assessment_run_id"]
    assert len(draft["draft"]["criteria"]) == 9
    assert "G1-E02" in draft["draft"]["criteria"]["G1-C02"]["missing_evidence_ids"]
    assert draft["draft"]["evidence"] == []
    assert "outcome" not in draft["draft"]
    assert all(not row["reviewer_findings"] for row in draft["draft"]["criteria"].values())


@pytest.mark.parametrize("field", ["product_version", "software_version"])
def test_missing_explicit_version(exports, field):
    with pytest.raises(ValueError, match="version must be entered explicitly"):
        build_draft(validate_uploads(*exports), {**IDENTITY, field: ""})


@pytest.mark.parametrize("label", ["Another fictional product 1.0", "Fictional Imaging AI 2.0"])
def test_product_or_recorded_version_mismatch(exports, label):
    raw, profile, assessment, _ = exports
    changed = json.loads(profile)
    changed["product"]["PIP-001"] = label
    with pytest.raises(ValueError, match="PIP-001 differs"):
        validate_uploads(raw, serialize(changed).encode(), assessment)


def test_mixed_run_and_edited_export_rejected(exports):
    raw, profile, assessment, manifest = exports
    other = json.loads(profile)
    other["integration"]["INT-002"] = "Fictional second run with different scope"
    other_profile = serialize(other).encode()
    other_manifest = serialize(export_manifest(str(uuid4()), other_profile, assessment)).encode()
    with pytest.raises(ValueError, match="mixed runs"):
        validate_uploads(raw, profile, assessment, other_manifest)
    with pytest.raises(ValueError, match="mixed runs"):
        validate_uploads(raw, profile, assessment + b"\n", manifest)


def test_legacy_pair_is_unverified(exports):
    draft = build_draft(validate_uploads(*exports[:3]), IDENTITY)
    assert draft["provenance"] == {"status": "unverified", "assessment_run_id": None}
    assert draft["draft"]["snapshot_id"].startswith("unverified-")


def test_invalid_framework_and_bad_json(exports):
    raw, profile, assessment, _ = exports
    report = json.loads(assessment)
    report["frameworks"]["Canada"] = report["frameworks"].pop("Health Canada")
    with pytest.raises(ValueError, match="framework identifiers"):
        validate_uploads(raw, profile, serialize(report).encode())
    with pytest.raises(ValueError, match="invalid JSON"):
        validate_uploads(raw, profile, b'{"version":1,"version":2}')


def test_unknown_evidence_reference_rejected(exports):
    with pytest.raises(ValueError, match="Invalid conditional evidence request"):
        build_draft(validate_uploads(*exports), IDENTITY, conditional_requests={"G1-C01": ["G1-E99"]})


def test_conflicting_assessed_fact_remains_a_review_issue(exports):
    raw, profile, assessment, _ = exports
    assessed = json.loads(profile)
    assessed["product"]["PIP-002"] = "A different fictional intended use"
    inputs = validate_uploads(raw, serialize(assessed).encode(), assessment)
    row = build_draft(inputs, IDENTITY)["draft"]["criteria"]["G1-C02"]
    assert row["state"] == "Manual review required"
    assert row["assertion_conflicts"][0]["confirmed"] == PRODUCT["PIP-002"]
    assert row["reviewer_findings"] == []


def test_streamlit_handoff_and_changed_upload(exports):
    app = AppTest.from_file(str(ROOT / "app/gate1_handoff/pilot.py"), default_timeout=30).run()
    for i, data in enumerate(exports):
        app.file_uploader[i].set_value((f"export-{i}.json", data, "application/json"))
    app.run()
    assert not app.exception and not app.error
    assert not app.get("download_button")
    for widget, value in zip(app.text_input, IDENTITY.values(), strict=True):
        widget.set_value(value)
    app.button[0].click().run()
    assert any("Check the supplied identifiers" in w.value for w in app.warning)
    assert not app.get("download_button")
    app.checkbox[0].check()
    with patch.object(st, "download_button", wraps=st.download_button) as downloads:
        app.button[0].click().run()
    package = json.loads(downloads.call_args.args[1])
    assert package["schema"] == "gate1-draft-evidence-request" and package["version"] == 1
    for key, raw in zip(("confirmed_profile", "d26_profile", "d26_assessment"), exports[:3], strict=True):
        assert package[key] == json.loads(raw)
    assert package["source_sha256"] == {
        name: sha256(raw).hexdigest() for name, raw in zip(
            ("chat_buddy_profile", "d26_profile", "d26_assessment", "d26_manifest"), exports, strict=True
        )
    }
    assert package["identity"] == {"origin": "explicit_handoff_input", **IDENTITY}
    assert package["draft"]["snapshot_id"] == json.loads(exports[3])["assessment_run_id"]
    assert set(package["d26_assessment"]["frameworks"]) == {"Health Canada", "FDA", "EU MDR", "EU AI Act"}
    assert set(package["draft"]["criteria"]) == {f"G1-C{i:02}" for i in range(1, 10)}
    assert "G1-E02" in package["draft"]["criteria"]["G1-C02"]["missing_evidence_ids"]
    assert "FICTIONAL-SPEC-1" in serialize(package["confirmed_profile"]["dataset_evidence"])
    assert not package["draft"]["evidence"] and "outcome" not in package["draft"]
    assert all(not row["reviewer_findings"] for row in package["draft"]["criteria"].values())
    assert not app.exception and not app.error
    assert sum(panel.label.startswith("G1-C") for panel in app.expander) == 9
    assert len(app.get("download_button")) == 1
    app.file_uploader[2].set_value(("edited.json", exports[2] + b" ", "application/json")).run()
    assert any("does not match" in error.value for error in app.error)
    assert not app.get("download_button")


def test_software_version_mismatch_is_blocked(exports):
    with pytest.raises(ValueError, match="Software version differs"):
        build_draft(validate_uploads(*exports), {**IDENTITY, "software_version": "2.0"})


def test_invalid_manifest_and_node(exports):
    raw, profile, assessment, manifest = exports
    invalid = json.loads(manifest)
    invalid["assessment_run_id"] = "malformed"
    with pytest.raises(ValueError, match="run ID"):
        validate_uploads(raw, profile, assessment, serialize(invalid).encode())
    report = json.loads(assessment)
    report["frameworks"]["FDA"]["nodes"][0]["rule_id"] = "FDA-D26-999"
    with pytest.raises(ValueError, match="unexpected or duplicate decision node"):
        validate_uploads(raw, profile, serialize(report).encode())
