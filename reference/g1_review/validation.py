"""Offline structural checks for draft G1 reviewer material. No gate outcomes."""

import json
from pathlib import Path

from jsonschema import Draft202012Validator

from app.chatbot.questionnaire_bridge import CONDITIONAL_FIELDS, QUESTIONNAIRE_FIELDS
from reference.audit.traceability import PREFIXES, TREES, literal_nodes
from reference.catalog.source_catalog import load_source_catalog
from reference.gate_registry.registry import load_registry, owner_condition


HERE = Path(__file__).resolve().parent


def read_json(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def validate_contract(contract, registry, catalog, nodes):
    """Return sorted findings. The contract can only describe a draft."""
    findings = []

    def add(code, subject):
        findings.append({"code": code, "subject": subject})

    gate = next(gate for gate in registry["gates"] if gate["id"] == "G1")
    ids = {group: {record["id"] for record in rows} for group, rows in gate["explicit_definitions"].items()}
    criteria = contract["criteria"]
    if (contract.get("schema_version") != 1 or contract.get("approval_status") != "draft_for_reviewer"
            or contract.get("source_mapping_status") != "candidate_context_not_verified"
            or contract.get("gate_id") != "G1" or not contract.get("unresolved_owner_decisions")):
        add("draft_status_required", "G1")
    if contract.get("source_document") != {
        "path": gate["document"], "sha256": gate["sha256"], "version": gate["document_version"],
    }:
        add("source_document_mismatch", "G1")
    if {row["criterion_id"] for row in criteria} != ids["criteria"] or len(criteria) != len(ids["criteria"]):
        add("criterion_inventory_mismatch", "G1")
    for key, group in (("evidence_definitions", "evidence"), ("manual_review_triggers", "manual_review"),
                       ("remediation_actions", "remediation"), ("output_definitions", "outputs")):
        if set(contract[key]) != ids[group]:
            add("definition_inventory_mismatch", key)
    candidates = set(contract["candidate_requirement_ids"])
    for rid in sorted(candidates):
        metadata = catalog["requirements"].get(rid, {}).get("metadata")
        if metadata is None:
            add("unknown_requirement", rid)
        elif rid not in gate["requirement_references"] or PREFIXES.get(rid.split("-")[0]) != metadata["Framework"]:
            add("requirement_context_mismatch", rid)

    node_index = {node: (framework, requirements, tags) for framework, node, requirements, tags in nodes}
    for criterion in criteria:
        cid = criterion["criterion_id"]
        for key in ("baseline_evidence_ids", "review_evidence_ids", "conditional_evidence_ids"):
            for eid in sorted(set(criterion[key]) - ids["evidence"]):
                add("unknown_evidence", f"{cid}/{eid}")
        for key, group in (("manual_review_trigger_ids", "manual_review"), ("remediation_action_ids", "remediation")):
            for identifier in sorted(set(criterion[key]) - ids[group]):
                add("unknown_definition", f"{cid}/{identifier}")
        for binding in criterion["input_paths"]:
            path = binding["path"]
            section, _, field = path.partition(".")
            questionnaire = {"product": "D2.1", "ai_function": "D2.2"}.get(section)
            known = field in QUESTIONNAIRE_FIELDS.get(questionnaire, ())
            conditional = field in CONDITIONAL_FIELDS and (
                (section == "product" and (field.startswith("PIP-") or field == "TRAINING-DETAILS"))
                or (section == "ai_function" and field.startswith("AIF-"))
            )
            if not (known or conditional):
                add("unknown_profile_path", f"{cid}/{path}")
            elif conditional and (binding["role"] != "conditional_when_active"
                                  or binding.get("activation") != owner_condition(field)):
                add("activation_mismatch", f"{cid}/{path}")
            elif known and (binding["role"] not in {"candidate_base_input", "review_context"}
                            or "activation" in binding):
                add("unexpected_activation", f"{cid}/{path}")
        for link in criterion["context_links"]:
            node = link["node_id"]
            if node not in node_index:
                add("unknown_decision_node", f"{cid}/{node}")
                continue
            framework, requirements, tags = node_index[node]
            if framework != link["framework"] or "G1" not in tags:
                add("node_context_mismatch", f"{cid}/{node}")
            for rid in link["requirement_ids"]:
                if rid not in candidates or rid not in requirements:
                    add("node_requirement_mismatch", f"{cid}/{node}/{rid}")
    return sorted(findings, key=lambda item: (item["code"], item["subject"]))


def condition_active(binding, values):
    condition = binding.get("activation")
    if condition is None:
        return True
    parent = binding["path"].split(".")[0] + "." + condition["parent"]
    actual = values.get(parent)
    if condition["operator"] == "contains_any":
        return isinstance(actual, list) and any(option in actual for option in condition["values"])
    return actual in condition["values"]


def validate_evidence(records, scope, contract, catalog):
    """Check review material against an independently selected manufacturer snapshot.

    Scope supplies explicit product/software versions and an inventory of
    manufacturer record IDs with roles and flat, section-qualified confirmed fields.
    Findings describe record quality and are never gate or criterion outcomes.
    """
    schema = Draft202012Validator(read_json("evidence.schema.v1.json"),
                                  format_checker=Draft202012Validator.FORMAT_CHECKER)
    criteria = {row["criterion_id"]: row for row in contract["criteria"]}
    candidates = set(contract["candidate_requirement_ids"])
    findings = []
    linked_documents = set()
    seen = set()

    def add(code, subject, detail=None):
        finding = {"code": code, "subject": subject}
        if detail is not None:
            finding["detail"] = detail
        findings.append(finding)

    for field in ("product_id", "product_version", "software_version"):
        value = scope.get(field)
        if not isinstance(value, str) or not value.strip():
            add("missing_snapshot_identity", field)
    for index, record in enumerate(records):
        errors = sorted(schema.iter_errors(record), key=lambda err: (list(map(str, err.absolute_path)), err.validator))
        if errors:
            for error in errors:
                path = ".".join(map(str, error.absolute_path)) or "record"
                add("invalid_schema", f"record[{index}]/{path}", f"Fails {error.validator} constraint.")
            continue
        eid = record["evidence_id"]
        if eid in seen:
            add("duplicate_evidence_id", eid)
            continue
        seen.add(eid)
        valid_link = True
        for field in ("product_id", "product_version", "software_version"):
            if record[field] != scope.get(field):
                add("product_scope_mismatch", f"{eid}/{field}")
                valid_link = False
        owner = scope["records"].get(record["manufacturer_record_id"])
        if owner is None:
            add("unknown_manufacturer_record", eid)
            valid_link = False
        bindings = {}
        allowed_evidence = set()
        for cid in record["criteria"]:
            criterion = criteria.get(cid)
            if criterion is None:
                add("unknown_criterion", f"{eid}/{cid}")
                valid_link = False
                continue
            if owner is not None and owner["role"] not in criterion["record_roles"]:
                add("manufacturer_record_role_mismatch", f"{eid}/{cid}")
                valid_link = False
            bindings.update((item["path"], item) for item in criterion["input_paths"])
            allowed_evidence.update(criterion["review_evidence_ids"] + criterion["conditional_evidence_ids"])
        for gate_evidence in sorted(set(record["gate_evidence_ids"]) - allowed_evidence):
            add("unlinked_evidence_definition", f"{eid}/{gate_evidence}")
            valid_link = False
        for path in record["profile_fields"]:
            binding = bindings.get(path)
            if binding is None:
                add("field_outside_criterion", f"{eid}/{path}")
                valid_link = False
            elif owner is not None:
                if path.split(".")[0] + "_profile" != owner["role"]:
                    add("field_record_mismatch", f"{eid}/{path}")
                    valid_link = False
                elif not condition_active(binding, owner["fields"]):
                    add("inactive_profile_field", f"{eid}/{path}")
                    valid_link = False
                elif owner["fields"].get(path) in (None, "", []):
                    add("missing_profile_field", f"{eid}/{path}")
                    valid_link = False
        if record["origin"] == "regulatory_source":
            source = record["regulatory_source"]
            requirement = catalog["requirements"].get(source["requirement_id"], {})
            if source["requirement_id"] not in candidates or not any(
                link["source_id"] == source["source_id"] and link["status"] == "resolved"
                for link in requirement.get("source_links", [])
            ):
                add("unresolved_regulatory_reference", eid)
        for assessment in record["criterion_assessments"]:
            if assessment["criterion_id"] not in record["criteria"]:
                add("unlinked_criterion_assessment", eid)
        status = record["review"]["status"]
        if status != "verified":
            add("evidence_" + status, eid)
        for issue in record["issues"]:
            add("evidence_issue_" + issue["kind"], eid, issue["description"])
        if valid_link and record["origin"] == "supporting_document":
            for cid in record["criteria"]:
                criterion = criteria[cid]
                relevant = set(criterion["review_evidence_ids"] + criterion["conditional_evidence_ids"])
                linked_documents.update((cid, definition) for definition in relevant & set(record["gate_evidence_ids"]))

    for cid, criterion in criteria.items():
        expected = set(criterion["baseline_evidence_ids"]) | (
            set(criterion["conditional_evidence_ids"]) & set(scope.get("requested_conditional_evidence", []))
        )
        for definition in sorted(expected):
            if (cid, definition) not in linked_documents:
                add("missing_linked_document", f"{cid}/{definition}")

    return sorted(findings, key=lambda item: (item["code"], item["subject"], item.get("detail", "")))


def main():
    contract = read_json("contract.v1.json")
    findings = validate_contract(contract, load_registry(), load_source_catalog(), literal_nodes(TREES))
    print(json.dumps({"approval_status": contract["approval_status"], "findings": findings}, indent=2))
    return int(bool(findings))


if __name__ == "__main__":
    raise SystemExit(main())
