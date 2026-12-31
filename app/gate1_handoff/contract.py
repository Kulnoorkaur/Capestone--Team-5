"""Validate offline inputs and build a versioned, draft-only Gate 1 handoff."""

import json
from uuid import UUID

from app.chatbot.profile_io import load_combined_profile
from app.deliverable_2.integration.export_manifest import digest, export_manifest
from reference.audit.traceability import TREES, literal_nodes
from reference.g1_prototype.workflow import prepare_assessment

DISCLAIMER = "Draft Gate 1 Evidence-Request Preview — Not a Regulatory Approval or Readiness Determination."
IDENTITY_FIELDS = {
    "product_id": "Product ID",
    "product_version": "Product version",
    "software_id": "Software ID",
    "software_version": "Software version",
    "product_record_id": "Product record ID",
    "function_record_id": "AI-function record ID",
}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}.")
        result[key] = value
    return result


def read_object(data, label):
    try:
        result = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)
        serialize(result)  # Reject nonfinite numbers, including float overflow.
    except (ValueError, RecursionError) as error:
        raise ValueError(f"{label}: invalid JSON ({error}).") from error
    if not isinstance(result, dict):
        raise ValueError(f"{label}: expected a JSON object.")
    return result


def serialize(record):
    return json.dumps(record, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False)


def validate_assessment(assessment):
    expected = {}
    for framework, node_id, requirement_ids, gate_ids in literal_nodes(TREES):
        expected.setdefault(framework, {})[node_id] = (requirement_ids, gate_ids)
    frameworks = assessment.get("frameworks")
    if assessment.get("version") != "D2.6-V1" or not isinstance(frameworks, dict):
        raise ValueError("Expected a D2.6-V1 decision-tree export.")
    if frameworks.keys() != expected.keys():
        raise ValueError("Invalid D2.6 framework identifiers. Supply all four framework trees.")
    for framework, tree in frameworks.items():
        nodes = tree.get("nodes") if isinstance(tree, dict) else None
        if not isinstance(nodes, list):
            raise ValueError(f"{framework}: expected a decision-node list.")
        remaining = expected[framework].copy()
        for node in nodes:
            node_id = node.get("rule_id") if isinstance(node, dict) else None
            if not isinstance(node_id, str) or node_id not in remaining:
                raise ValueError(f"{framework}: unexpected or duplicate decision node {node_id!r}.")
            requirements, gates = remaining.pop(node_id)
            sources = node.get("sources")
            if (
                node.get("requirement_ids") != requirements
                or not isinstance(sources, list)
                or [row.get("id") if isinstance(row, dict) else None for row in sources] != requirements
                or not all(row.get("source") is None or isinstance(row["source"], str) for row in sources)
                or node.get("status") not in (
                    "MANUAL REGULATORY REVIEW REQUIRED", "PROVISIONAL FACT PATTERN — QUALIFIED REVIEW REQUIRED"
                )
                or node.get("gate_ids") != gates
            ):
                raise ValueError(f"{framework}/{node_id}: invalid requirement, source, gate, or status data.")
        if remaining:
            raise ValueError(f"{framework}: missing decision nodes: {', '.join(remaining)}.")


def validate_uploads(backup_bytes, profile_bytes, assessment_bytes, manifest_bytes=None):
    backup = read_object(backup_bytes, "Chat Buddy profile")
    if backup.get("version") != 3:
        raise ValueError("Supply a Chat Buddy version 3 confirmed profile.")
    load_combined_profile(backup_bytes, allow_d24=True, allow_d25=True)
    profile = read_object(profile_bytes, "D2.6 integrated profile")
    sections = ("product", "ai_function", "dataset_evidence", "risk_documentation", "integration")
    if (profile.get("schema_version") != "D2.6-V1"
            or any(not isinstance(profile.get(section), dict) for section in sections)
            or not isinstance(profile.get("algorithms"), list)
            or not all(isinstance(record, dict) for record in profile["algorithms"])):
        raise ValueError("Expected the complete D2.6-V1 integrated profile export.")
    label = backup["product"].get("PIP-001")
    assessed_label = profile["product"].get("PIP-001")
    if not all(isinstance(value, str) and value.strip() and value.strip().casefold() != "unknown"
               for value in (label, assessed_label)):
        raise ValueError("Both profiles must record the product name and version in PIP-001.")
    if label.strip() != assessed_label.strip():
        raise ValueError("PIP-001 differs between Chat Buddy and D2.6. Verify the product name and version.")

    assessment = read_object(assessment_bytes, "D2.6 assessment")
    validate_assessment(assessment)
    checksums = {
        "chat_buddy_profile": digest(backup_bytes),
        "d26_profile": digest(profile_bytes),
        "d26_assessment": digest(assessment_bytes),
    }
    provenance = {"status": "unverified", "assessment_run_id": None}
    if manifest_bytes is not None:
        manifest = read_object(manifest_bytes, "D2.6 manifest")
        run_id = manifest.get("assessment_run_id")
        try:
            canonical_id = str(UUID(run_id)) if isinstance(run_id, str) else None
        except ValueError:
            canonical_id = None
        if not canonical_id or canonical_id != run_id or type(manifest.get("version")) is not int:
            raise ValueError("Invalid D2.6 manifest version or assessment run ID.")
        software_version = manifest.get("declared_software_version")
        if software_version is not None and (
            not isinstance(software_version, str) or not software_version.strip()
            or software_version != software_version.strip()
        ):
            raise ValueError("Invalid software version declaration in the D2.6 manifest.")
        if manifest != export_manifest(run_id, profile_bytes, assessment_bytes, software_version=software_version):
            raise ValueError("D2.6 manifest does not match both JSON exports. Check for edits or mixed runs.")
        checksums["d26_manifest"] = digest(manifest_bytes)
        provenance = {"status": "manifest_matched", "assessment_run_id": run_id, "manifest": manifest}

    return {
        "confirmed_profile": backup,
        "d26_profile": profile,
        "d26_assessment": assessment,
        "source_sha256": checksums,
        "provenance": provenance,
    }


def build_draft(inputs, identity, *, conditional_requests=None):
    """Create a fresh request package. No document review records are imported."""
    values = {}
    for field, label in IDENTITY_FIELDS.items():
        value = identity.get(field)
        if not isinstance(value, str) or not value.strip() or value.strip().casefold() == "unknown":
            raise ValueError(f"{label} must be entered explicitly.")
        values[field] = value.strip()
    checksums = inputs["source_sha256"]
    provenance = inputs["provenance"]
    declared_version = provenance.get("manifest", {}).get("declared_software_version")
    if declared_version is not None and values["software_version"] != declared_version:
        raise ValueError("Software version differs from the declaration in the D2.6 manifest.")
    # This local identifier identifies the preview inputs only. It is not a D2.6 run ID.
    snapshot_id = provenance["assessment_run_id"] or "unverified-" + digest(
        serialize([checksums["d26_profile"], checksums["d26_assessment"]]).encode("utf-8")
    )
    scope = {key: values[key] for key in ("product_id", "product_version", "software_version")}
    draft = prepare_assessment(
        serialize(inputs["confirmed_profile"]), assessment_id=f"G1-draft-{snapshot_id}", identity=scope,
        product_record_id=values["product_record_id"], function_record_id=values["function_record_id"],
        snapshot={"id": snapshot_id, "profile": inputs["d26_profile"], "assessment": inputs["d26_assessment"]},
        conditional_requests=conditional_requests,
    )
    return {
        "schema": "gate1-draft-evidence-request", "version": 1, "disclaimer": DISCLAIMER,
        "identity": {"origin": "explicit_handoff_input", **values},
        "chat_buddy_profile_version": inputs["confirmed_profile"]["version"],
        **inputs,
        "draft": draft,
    }
