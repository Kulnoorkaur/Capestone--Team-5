"""Offline G1 reviewer workflow. Regulatory assessment remains outside this module."""

from copy import deepcopy
from datetime import datetime
from hashlib import sha256
import json

from app.chatbot.profile_io import load_combined_profile, load_confirmed_profile
from reference.audit.traceability import TREES, literal_nodes
from reference.catalog.source_catalog import load_source_catalog, resolve_requirement
from reference.g1_review.validation import condition_active, read_json, validate_contract, validate_evidence
from reference.gate_registry.registry import load_registry


REVIEW_STATES = {"Under review", "Reviewer confirmed", "Reviewer rejected", "Manual review required"}
NON_LINK_ERRORS = {
    "duplicate_evidence_id", "product_scope_mismatch", "unknown_manufacturer_record",
    "manufacturer_record_role_mismatch", "unknown_criterion", "unlinked_evidence_definition",
    "field_outside_criterion", "field_record_mismatch", "inactive_profile_field", "missing_profile_field",
    "unresolved_regulatory_reference", "unlinked_criterion_assessment",
}
REQUIRED_IDENTITY = ("product_id", "product_version", "software_version")


def fingerprint(value):
    encoded = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return sha256(encoded.encode()).hexdigest()


def require_text(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{label} must be explicit.")
    return value


def validate_timestamp(value):
    timestamp = datetime.fromisoformat(require_text(value, "Review timestamp"))
    if timestamp.utcoffset() is None:
        raise ValueError("Review timestamp must include a time zone.")
    return timestamp


def profile_scope(raw, identity, product_record_id, function_record_id, additional_functions):
    """Load a confirmed v3 backup. Separately confirmed D2.2 maps are optional."""
    load_combined_profile(raw, allow_d24=True, allow_d25=True)
    profile = json.loads(raw)
    if profile["version"] != 3:
        raise ValueError("Supply a confirmed Chat Buddy v3 profile.")
    scope = {key: require_text(identity.get(key), key) for key in REQUIRED_IDENTITY}
    scope["records"] = {}

    def add(record_id, section, answers):
        require_text(record_id, "Manufacturer record ID")
        if record_id in scope["records"]:
            raise ValueError(f"Duplicate manufacturer record ID: {record_id}")
        scope["records"][record_id] = {
            "role": section + "_profile",
            "fields": {f"{section}.{field}": value for field, value in answers.items()},
        }

    add(product_record_id, "product", profile["product"])
    add(function_record_id, "ai_function", profile["ai_function"])
    for record_id, answers in sorted(additional_functions.items()):
        sections = load_confirmed_profile(json.dumps(answers))
        if sections["product"]:
            raise ValueError(f"Additional function {record_id} contains product answers.")
        add(record_id, "ai_function", sections["ai_function"])
    return profile, scope


def compare_assertions(scope, snapshot_profile, primary_ids, assertions):
    """Flag exact same-record disagreements; do not infer semantic contradictions."""
    claims = {}
    for record_id, section in primary_ids:
        for field, value in snapshot_profile[section].items():
            path = f"{section}.{field}"
            if path in scope["records"][record_id]["fields"]:
                claims.setdefault((record_id, path), []).append(value)
    for assertion in assertions:
        record_id, path = assertion["record_id"], assertion["path"]
        if record_id not in scope["records"] or path not in scope["records"][record_id]["fields"]:
            raise ValueError(f"Assertion does not identify a confirmed field: {record_id}/{path}")
        claims.setdefault((record_id, path), []).append(assertion["value"])

    def normalized(value):
        if isinstance(value, list) and all(isinstance(item, str) for item in value):
            return sorted(value)
        return value

    conflicts = []
    for (record_id, path), values in sorted(claims.items()):
        confirmed = scope["records"][record_id]["fields"][path]
        if any(normalized(value) != normalized(confirmed) for value in values):
            conflicts.append({"manufacturer_record_id": record_id, "path": path, "confirmed": confirmed,
                              "competing_values": values})
    return conflicts


def context_trace(mapping, snapshot_nodes, catalog):
    node = snapshot_nodes.get(mapping["node_id"])
    recorded = {}
    if node is not None:
        recorded = {entry["id"]: entry for entry in node.get("sources", [])}
    links = []
    for rid in mapping["requirement_ids"]:
        resolution = resolve_requirement(catalog, rid)
        snapshot_source = recorded.get(rid, {})
        source_ids = {link["source_id"] for link in resolution["source_links"] if link["status"] == "resolved"}
        snapshot_ids = set(part.strip() for part in
                           (snapshot_source.get("source") or "").replace(",", ";").split(";") if part.strip())
        unresolved = (not source_ids or source_ids != snapshot_ids or
                      not snapshot_source.get("pinpoint") or
                      resolution["pinpoint_status"] != "recorded_unverified" or
                      snapshot_source["pinpoint"] != resolution["source_pinpoint"] or
                      any(link["status"] != "resolved" for link in resolution["source_links"]))
        links.append({
            "requirement_id": rid, "mapping_status": "unresolved" if unresolved else "candidate_context",
            "review_status": resolution["review_status"],
            "requirement_level_pinpoint": resolution["source_pinpoint"],
            "snapshot_reference": snapshot_source or None,
            "source_links": resolution["source_links"],
            "issue_links": resolution["unresolved_question_links"],
        })
    return {
        "framework": mapping["framework"], "node_id": mapping["node_id"],
        "snapshot_status": node.get("status") if node else None,
        "node_link_status": "recorded" if node else "missing",
        "requirements": links,
    }


def index_snapshot(snapshot):
    report = snapshot["assessment"]
    version = "D2.6-V1"
    if report.get("version") != version or snapshot["profile"].get("schema_version") != version:
        raise ValueError("Supply the D2.6 integrated profile and matching decision-tree JSON.")
    if set(report["frameworks"]) != {"Health Canada", "FDA", "EU MDR", "EU AI Act"}:
        raise ValueError("D2.6 snapshot must preserve four separate frameworks.")
    index = {}
    for framework, tree in report["frameworks"].items():
        for node in tree["nodes"]:
            if node["rule_id"] in index:
                raise ValueError("Duplicate D2.6 snapshot node.")
            index[node["rule_id"]] = framework, node
    for section in ("product", "ai_function"):
        if not isinstance(snapshot["profile"].get(section), dict):
            raise ValueError(f"D2.6 snapshot lacks its {section} map.")
    return index


def evidence_index(evidence, findings):
    invalid_positions = {item["subject"].split("/", 1)[0] for item in findings
                         if item["code"] == "invalid_schema"}
    invalid_links = {item["subject"] for item in findings if item["code"] in NON_LINK_ERRORS}
    invalid_links.update(subject.rsplit("/", 1)[0] for subject in tuple(invalid_links) if "/" in subject)
    return {
        item["evidence_id"]: item for index, item in enumerate(evidence)
        if f"record[{index}]" not in invalid_positions and item["evidence_id"] not in invalid_links
    }


def criterion_record(row, scope, snapshot, indexed_nodes, catalog, conflicts, evidence, requests, applicability):
    cid = row["criterion_id"]
    fields = []
    for record_id, record in sorted(scope["records"].items()):
        prefix = record["role"].removesuffix("_profile") + "."
        for binding in row["input_paths"]:
            path = binding["path"]
            if not path.startswith(prefix):
                continue
            value = record["fields"].get(path)
            active = condition_active(binding, record["fields"])
            activation = "active" if active else "inactive"
            if not active and binding.get("activation"):
                parent = f"{path.split('.')[0]}.{binding['activation']['parent']}"
                if record["fields"].get(parent) in (None, "", [], "Unknown"):
                    activation = "parent_unresolved"
            present = value not in (None, "", []) and not (
                isinstance(value, str) and (value.strip().casefold() in {"", "unknown", "not known"}
                                            or value.strip().casefold().startswith("unknown:"))
            )
            fields.append({"manufacturer_record_id": record_id, "path": path, "role": binding["role"],
                           "active": active, "activation_status": activation, "confirmed_assertion": value,
                           "available": active and present})
    pairs = {(item["manufacturer_record_id"], item["path"]) for item in fields if item["active"]}
    disagreements = [item for item in conflicts if (item["manufacturer_record_id"], item["path"]) in pairs]
    trace = []
    for mapping in row["context_links"]:
        framework, node = indexed_nodes.get(mapping["node_id"], (None, None))
        trace.append(context_trace(mapping, {mapping["node_id"]: node} if framework == mapping["framework"] else {},
                                   catalog))
    records = [item for item in evidence.values() if cid in item["criteria"]]
    document_ids = {definition for item in records if item["origin"] == "supporting_document"
                    for definition in item["gate_evidence_ids"]}
    expected = set(row["baseline_evidence_ids"]) | set(requests)
    missing = sorted(expected - document_ids)
    unresolved = any(item["node_link_status"] == "missing" or any(
        link["mapping_status"] == "unresolved" for link in item["requirements"]
    ) for item in trace)
    unresolved_evidence = [
        item["evidence_id"] for item in records
        if item["review"]["status"] in {"conflicting", "insufficient"}
        or item["issues"]
    ]
    gaps = [field for field in fields if (field["active"] and not field["available"])
            or field["activation_status"] == "parent_unresolved"]
    if disagreements or unresolved or applicability or unresolved_evidence:
        state = "Manual review required"
    elif missing:
        state = "Evidence missing"
    elif document_ids:
        state = "Evidence submitted"
    else:
        state = "Not reviewed"
    remediation = [
        {"id": f"{cid}/evidence/{definition}", "kind": "request_document", "evidence_definition_id": definition,
         "status": "open", "basis": "Proposed G1 document category lacks a version-matched link."}
        for definition in missing
    ]
    if gaps:
        remediation.append({"id": f"{cid}/assertions", "kind": "clarify_candidate_inputs", "status": "open",
                            "basis": "One or more active candidate assertions are unavailable."})
    for flag, kind in ((disagreements or unresolved_evidence, "reconcile_evidence_issue"),
                       (unresolved or applicability, "verify_source_or_applicability")):
        if flag:
            remediation.append({"id": f"{cid}/{kind}", "kind": kind, "status": "open"})
    return {
        "gate_id": "G1", "criterion_id": cid, "label": row["label"], "state": state,
        **{key: scope[key] for key in REQUIRED_IDENTITY}, "snapshot_id": snapshot["id"],
        "manufacturer_record_ids": sorted({item["manufacturer_record_id"] for item in fields}),
        "profile_fields": fields, "candidate_assertion_gaps": gaps, "assertion_conflicts": disagreements,
        "evidence_ids": sorted(item["evidence_id"] for item in records),
        "evidence_links": [{
            "evidence_id": item["evidence_id"], "manufacturer_record_id": item["manufacturer_record_id"],
            "origin": item["origin"], "document_version": item.get("document", {}).get("version"),
            "product_version": item["product_version"], "software_version": item["software_version"],
        } for item in sorted(records, key=lambda item: item["evidence_id"])],
        "missing_evidence_ids": missing, "required_evidence_ids": sorted(expected),
        "evidence_conflicts_or_insufficiency": unresolved_evidence, "applicability_questions": applicability,
        "regulatory_context": trace, "reviewer_findings": [], "remediation": remediation, "history": [],
    }


def prepare_assessment(raw_profile, *, assessment_id, identity, product_record_id, function_record_id, snapshot,
                       additional_functions=None, evidence=(), assertions=(), conditional_requests=None,
                       applicability_questions=None, previous=None):
    """Create an assessment revision. Existing snapshots and findings are never edited."""
    require_text(assessment_id, "Assessment ID")
    require_text(snapshot["id"], "D2.6 snapshot ID")
    profile, scope = profile_scope(raw_profile, identity, product_record_id, function_record_id,
                                   additional_functions or {})
    scope = deepcopy(scope)
    evidence = deepcopy(list(evidence))
    conditional_requests = deepcopy(conditional_requests or {})
    applicability_questions = deepcopy(applicability_questions or {})
    indexed_nodes = index_snapshot(snapshot)
    contract = read_json("contract.v1.json")
    catalog = load_source_catalog()
    if validate_contract(contract, load_registry(), catalog, literal_nodes(TREES)):
        raise ValueError("The draft G1 contract failed validation.")
    criteria_by_id = {row["criterion_id"]: row for row in contract["criteria"]}
    for cid, requested in conditional_requests.items():
        allowed = criteria_by_id.get(cid, {}).get("conditional_evidence_ids", [])
        if cid not in criteria_by_id or not isinstance(requested, list) or set(requested) - set(allowed):
            raise ValueError(f"Invalid conditional evidence request for {cid}")
    for cid, questions in applicability_questions.items():
        if cid not in criteria_by_id or not isinstance(questions, list):
            raise ValueError(f"Invalid applicability questions for {cid}")
        for question in questions:
            require_text(question, "Applicability question")

    # Conditional documents are requested per criterion in the prototype.
    findings = validate_evidence(evidence, scope, contract, catalog)
    valid = evidence_index(evidence, findings)
    conflicts = compare_assertions(scope, snapshot["profile"],
                                   [(product_record_id, "product"), (function_record_id, "ai_function")], assertions)
    profile_digest = fingerprint({"backup": profile, "scope": scope})
    snapshot_digest = fingerprint(snapshot)
    if previous is not None and (previous["assessment_id"] != assessment_id
                                 or previous["scope"]["product_id"] != scope["product_id"]):
        raise ValueError("Reassessment must retain the assessment and product identity.")
    if (previous is not None and previous["snapshot_id"] == snapshot["id"]
            and previous["snapshot_sha256"] != snapshot_digest):
        raise ValueError("A changed D2.6 snapshot must have a new ID.")
    rows = {
        row["criterion_id"]: criterion_record(
            row, scope, snapshot, indexed_nodes, catalog, conflicts, valid,
            conditional_requests.get(row["criterion_id"], []),
            applicability_questions.get(row["criterion_id"], []),
        ) for row in contract["criteria"]
    }
    history = []
    if previous is not None:
        history = deepcopy(previous["history"]) + [{
            "revision": previous["revision"], "profile_sha256": previous["profile_sha256"],
            "snapshot_id": previous["snapshot_id"], "snapshot_sha256": previous["snapshot_sha256"],
            "scope": deepcopy(previous["scope"]), "confirmed_profile": deepcopy(previous["confirmed_profile"]),
            "criteria": deepcopy(previous["criteria"]),
            "evidence": deepcopy(previous["evidence"]),
        }]
    return {
        "schema_version": 1, "gate_id": "G1", "contract_status": contract["approval_status"],
        "contract_sha256": fingerprint(contract), "assessment_id": assessment_id,
        "revision": 1 if previous is None else previous["revision"] + 1,
        "profile_sha256": profile_digest, "snapshot_id": snapshot["id"], "snapshot_sha256": snapshot_digest,
        "scope": scope, "confirmed_profile": profile, "criteria": rows, "evidence": evidence,
        "evidence_validation_findings": [item for item in findings if item["code"] != "missing_linked_document"],
        "history": history,
    }


def record_review(assessment, *, criterion_id, state, reviewer, evidence_ids, finding, timestamp, rationale,
                  outstanding_issues, required_remediation):
    """Append an explicit reviewer action to the current revision."""
    if state not in REVIEW_STATES:
        raise ValueError("An explicit reviewer workflow state is required.")
    for value, label in ((reviewer, "Reviewer identity or role"), (finding, "Verification finding"),
                         (rationale, "Rationale")):
        require_text(value, label)
    when = validate_timestamp(timestamp)
    for values, label in ((evidence_ids, "Evidence references"), (outstanding_issues, "Outstanding issues"),
                          (required_remediation, "Required remediation")):
        if not isinstance(values, list):
            raise ValueError(f"{label} must be an explicit list.")
        for value in values:
            require_text(value, label)
    row = assessment["criteria"][criterion_id]
    if len(set(evidence_ids)) != len(evidence_ids) or set(evidence_ids) - set(row["evidence_ids"]):
        raise ValueError("Reviewer references must identify distinct, linked criterion evidence.")
    if row["history"] and when < validate_timestamp(row["history"][-1]["timestamp"]):
        raise ValueError("Review timestamps must preserve chronological order.")
    if state in {"Reviewer confirmed", "Reviewer rejected"} and not evidence_ids:
        raise ValueError("A disposition requires linked evidence.")
    if state == "Reviewer confirmed":
        documents = {definition for item in assessment["evidence"] if item.get("evidence_id") in evidence_ids
                     and item["origin"] == "supporting_document" and item["review"]["status"] != "conflicting"
                     and item["review"]["status"] != "insufficient" and not item["issues"]
                     for definition in item["gate_evidence_ids"]}
        if (not documents or set(row["required_evidence_ids"]) - documents or outstanding_issues
                or required_remediation or row["assertion_conflicts"] or row["applicability_questions"]
                or row["evidence_conflicts_or_insufficiency"] or any(
                    context["node_link_status"] != "recorded"
                    or any(link["mapping_status"] == "unresolved" for link in context["requirements"])
                    for context in row["regulatory_context"]
                )):
            raise ValueError("Reviewer confirmation requires linked documents and resolution of material blockers.")
    updated = deepcopy(assessment)
    target = updated["criteria"][criterion_id]
    event = {
        "reviewer": reviewer, "criterion_id": criterion_id, "evidence_ids": evidence_ids.copy(),
        "finding": finding, "timestamp": timestamp, "rationale": rationale,
        "outstanding_issues": outstanding_issues.copy(), "required_remediation": required_remediation.copy(),
        "from_state": target["state"], "to_state": state,
    }
    target["state"] = state
    target["reviewer_findings"].append(event)
    target["history"].append({"timestamp": timestamp, "from_state": event["from_state"], "to_state": state})
    for index, action in enumerate(required_remediation, 1):
        target["remediation"].append({"id": f"{criterion_id}/review/{len(target['history'])}/{index}",
                                      "kind": "reviewer_request", "status": "open", "basis": action,
                                      "reviewer": reviewer})
    return updated
