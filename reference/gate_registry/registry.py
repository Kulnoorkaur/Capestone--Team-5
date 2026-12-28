"""Read-only extraction and structural validation of draft stage-gate contracts."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from zipfile import ZipFile
from xml.etree import ElementTree

from app.chatbot.d24_metadata import load_metadata
from app.chatbot.d25_metadata import load_d25_fields
from app.chatbot.questionnaire_bridge import CONDITIONAL_FIELDS, MULTISELECT_FIELDS, QUESTIONNAIRE_FIELDS
from app.deliverable_2.questionnaires.algorithm_change_control import FIELDS
from reference.audit.traceability import ARCHITECTURE, PREFIXES, ROOT, TREES, WORKBOOK
from reference.audit.traceability import architecture_gates, literal_nodes, workbook_rows

HERE = Path(__file__).resolve().parent
GATE_IDS = tuple(f"G{i}" for i in range(1, 11))
CANONICAL_TITLES = {"G9": "Submission Readiness", "G10": "Post-Market Planning"}
FIELD = r"(?:PIP|AIF|ACC|DEP|RCD|CYB|UID|DOC|INT)-\d{3}(?:-[A-Za-z]+)?|TRAINING-DETAILS"
REQUIREMENT = r"(?:HC|FDA|MDR|AIA)-(?!D26)[A-Z]+-\d{2}"
NODE = r"(?:HC|FDA|MDR|AIA)-D26-\d{2}"
ENTRY = re.compile(r"(G\d+)-(C|E|O|MR|RA|A|R|T)\d{2}\b")
CONTRACT_GROUPS = {"C": "criteria", "E": "evidence", "O": "outputs", "MR": "manual_review",
                   "RA": "remediation", "A": "remediation", "R": "decision_rules", "T": "test_examples"}
# Section-level references in a specification do not imply a writable field.
DEP_GROUPS = frozenset(f"DEP-{number:03d}" for number in range(1, 37))


def read_json(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


def identifiers(pattern, content):
    return sorted(set(re.findall(r"(?<![\w-])(?:" + pattern + r")(?![\w-])", content)))


def document_blocks(path):
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with ZipFile(path) as archive:
        body = ElementTree.fromstring(archive.read("word/document.xml")).find(ns + "body")

    def paragraph(element):
        return "".join(node.text or "" for node in element.iter(ns + "t")).strip()

    for block in body:
        if block.tag == ns + "p":
            value = paragraph(block)
            if value:
                yield value
        elif block.tag == ns + "tbl":
            yield [["\n".join(paragraph(p) for p in cell.iter(ns + "p")).strip()
                    for cell in row.findall(ns + "tc")] for row in block.findall(ns + "tr")]


def gate_blocks(path):
    current = None
    for block in document_blocks(path):
        if isinstance(block, list):
            for row in block:
                if len(row) < 2 or row[0] != "Gate":
                    continue
                match = re.match(r"^(G\d+)\s*[-—–]\s*(.+)$", row[1])
                if match:
                    if current is not None:
                        yield current
                    current = (match[1], match[2], [])
                    break
        if current is not None:
            current[2].append(block)
    if current is not None:
        yield current


def extract_gate(gate_id, title, blocks, document):
    control = {row[0]: row[1] for row in blocks[0] if len(row) == 2}
    sections = {0: []}
    entries = {group: [] for group in CONTRACT_GROUPS.values()}
    current = 0
    for block in blocks[1:]:
        if isinstance(block, str):
            heading = re.match(
                r"^(1[0-3]|[1-9])\.\s+(?:Gate Identification|Purpose and Scope|Required Profile Inputs|"
                r"Applicable Regulatory Frameworks|Regulatory Requirements and Traceability|Required Evidence|"
                r"(?:Regulatory Classification )?Assessment Criteria|Gate Outcomes|Manual (?:Regulatory )?Review Triggers|"
                r"Remediation Actions|Gate Output Record|Dependencies on Other Gates|Verification and Integration Checklist)",
                block,
            )
            if heading:
                current = int(heading[1])
                sections[current] = []
        else:
            for row in block:
                match = ENTRY.fullmatch(row[0]) if row else None
                if match and match[1] == gate_id:
                    entries[CONTRACT_GROUPS[match[2]]].append({"id": row[0], "cells": row[1:]})
        sections[current].append(block)
    content = json.dumps(blocks, ensure_ascii=False)
    inputs = json.dumps(sections.get(3, []), ensure_ascii=False)
    # Expand only explicit same-prefix numeric ranges in the input section.
    input_ids = set(identifiers(FIELD, inputs))
    for prefix, first, last in re.findall(
        r"\b(PIP|AIF|ACC|DEP|RCD|CYB|UID|DOC|INT)-(\d{3})[–—-](?:\1-)?(\d{3})\b", inputs
    ):
        input_ids.update(f"{prefix}-{number:03d}" for number in range(int(first), int(last) + 1))
    return {
        "id": gate_id, "title": title, "document": document["path"], "sha256": document["sha256"],
        "document_version": control.get("Version", control.get("Version / status")),
        "review_status": control.get("Review status", control.get("Version / status")),
        "owner": control.get("Gate owner", control.get("Owner")),
        "approval_status": "not_approved", "owner_approved_rules": [],
        "frameworks": list(PREFIXES.values()), "document_control": control,
        "profile_input_field_references": sorted(input_ids),
        "profile_field_references": sorted(input_ids | set(identifiers(FIELD, content))),
        "requirement_references": identifiers(REQUIREMENT, content),
        "decision_node_references": identifiers(NODE, content),
        "source_references": identifiers(r"SRC-[A-Z]+-\d+", content),
        "unresolved_question_references": identifiers(r"UQ-[A-Z0-9.]+-\d+", content),
        "explicit_definitions": entries,
        # Preserve the unmodified table cells and prose, including narrative-only
        # output definitions, conditional applicability, and unresolved questions.
        "document_sections": {str(key): value for key, value in sections.items()},
        "conditional_applicability": {
            "status": "unresolved_for_execution",
            "sections": ["3", "4", "6", "7"],
        },
    }


def load_registry(root=ROOT):
    manifest = read_json("documents.v1.json")
    documents = manifest["documents"]
    gates = []
    for document in documents:
        path = root / document["path"]
        if sha256(path.read_bytes()).hexdigest() != document["sha256"]:
            raise ValueError(f"Document checksum mismatch: {document['path']}")
        gates.extend(extract_gate(gid, title, blocks, document)
                     for gid, title, blocks in gate_blocks(path))
    pilot = read_json("g1-pilot.v1.json")
    return {
        "schema_version": manifest["schema_version"], "documents": documents, "gates": gates,
        "supporting_references": (
            "Regulatory IDs and node IDs are document citations. Their presence does not make them gate rules."
        ),
        "proposed_interpretations": read_json("relationships.v1.json"),
        "unresolved_mappings": [
            "D2.4 section identifiers need criterion-specific native paths and record scopes.",
            "Review shorthand field ranges against owner questionnaires before executing predicates.",
            "G9/G10 numbering, mixed-case precedence, and framework applicability require team approval.",
        ],
        "g1_pilot": pilot,
    }


def owner_fields():
    fields = set().union(*QUESTIONNAIRE_FIELDS.values(), CONDITIONAL_FIELDS)
    fields.update(field["id"] for field in FIELDS)
    fields.update(field.field_id for field in load_d25_fields())
    metadata = load_metadata()
    for scope in (*metadata.sections, "gmlp"):
        fields.update(metadata.field_ids(scope))
    return fields


def owner_condition(field):
    parent, trigger = CONDITIONAL_FIELDS[field]
    values = list(trigger) if isinstance(trigger, tuple) else [trigger]
    return {"parent": parent, "operator": "contains_any" if parent in MULTISELECT_FIELDS else "equals_any",
            "values": values}


def validate_registry(registry):
    tables, _ = workbook_rows(WORKBOOK)
    requirements = {r["Requirement ID"]: r["Framework"] for _, r in tables["Master Matrix"]}
    sources = {r["Source ID"] for _, r in tables["Source Register"]}
    issues = {r["Issue ID"] for _, r in tables["Unresolved Questions"]}
    node_records = {node: (fw, required) for fw, node, required, _ in literal_nodes(TREES)}
    fields = owner_fields()
    nodes = set(node_records)
    integration = {f"INT-{number:03d}" for number in range(1, 6)}
    findings = []

    def add(level, code, gate, detail):
        findings.append({"severity": level, "code": code, "gate": gate, "detail": detail})

    gates = registry["gates"]
    gate_counts = Counter(g["id"] for g in gates)
    for gid in sorted(gate_counts.keys() | set(GATE_IDS)):
        if gid not in GATE_IDS or gate_counts[gid] != 1:
            add("error", "gate_inventory", gid, f"Found {gate_counts[gid]} definitions.")
    document_hashes = {item["path"]: item["sha256"] for item in registry["documents"]}
    if len(document_hashes) != 9 or len(registry["documents"]) != 9:
        add("error", "document_inventory", None, "Expected nine distinct specifications.")
    for name, digest in document_hashes.items():
        path = ROOT / name
        if not path.is_file() or sha256(path.read_bytes()).hexdigest() != digest:
            add("error", "document_checksum", None, name)

    for gate in gates:
        gid = gate["id"]
        if document_hashes.get(gate["document"]) != gate["sha256"]:
            add("error", "gate_document", gid, gate["document"])
        if (not gate["review_status"] or gate["approval_status"] != "not_approved"
                or gate["owner_approved_rules"]):
            add("error", "draft_status", gid, "No source gate has documented team approval.")
        if gate["frameworks"] != list(PREFIXES.values()):
            add("error", "framework", gid, "Expected four separate framework references.")
        if gid in CANONICAL_TITLES and gate["title"] != CANONICAL_TITLES[gid]:
            add("error", "canonical_title", gid, gate["title"])
        for group, definitions in gate["explicit_definitions"].items():
            ids = Counter(entry["id"] for entry in definitions)
            for key, count in sorted(ids.items()):
                if count > 1 or not key.startswith(f"{gid}-"):
                    add("error", "definition_id", gid, f"{group}: {key} ({count})")
            if not ids and group in {"criteria", "evidence", "outputs"}:
                add("review", "unnumbered_definition", gid, group)
        for key in sorted(set(gate["profile_field_references"]) | set(gate["profile_input_field_references"])):
            if key in integration:
                add("review", "integration_field", gid, key)
            elif key in DEP_GROUPS and key not in fields:
                add("review", "section_field_mapping", gid, key)
            elif key not in fields:
                add("error", "unknown_field", gid, key)
        for key in gate["requirement_references"]:
            if key not in requirements:
                add("error", "unknown_requirement", gid, key)
            elif PREFIXES.get(key.split("-")[0]) != requirements[key]:
                add("error", "requirement_framework", gid, key)
        for key in gate["decision_node_references"]:
            if key not in nodes:
                add("error", "unknown_node", gid, key)
            else:
                framework, linked_requirements = node_records[key]
                if (PREFIXES.get(key.split("-")[0]) != framework or
                        any(requirements.get(rid) != framework for rid in linked_requirements)):
                    add("error", "node_framework", gid, key)
        for unknown in sorted(set(gate["source_references"]) - sources):
            add("review", "source_not_in_register", gid, unknown)
        for unknown in sorted(set(gate["unresolved_question_references"]) - issues):
            add("review", "issue_not_in_workbook", gid, unknown)

    design = dict(architecture_gates(ARCHITECTURE))
    for gid, title in CANONICAL_TITLES.items():
        if design.get(gid) != title:
            add("review", "canonical_architecture_conflict", gid,
                f"Specification: {title}; architecture: {design.get(gid)}.")
    validate_relationships(registry["proposed_interpretations"], add)
    validate_pilot(registry, fields, add)
    return findings


def validate_relationships(relationships, add):
    progression = {gate: set() for gate in GATE_IDS}
    seen = set()
    for edge in relationships:
        source, target, kind = edge["from"], edge["to"], edge["kind"]
        key = (source, target, kind)
        if (source not in progression or target not in progression or source == target
                or kind not in {"progression", "supporting", "reassessment"}
                or key in seen or not edge.get("basis")):
            add("error", "invalid_dependency", source, repr(edge))
            continue
        seen.add(key)
        if kind == "progression":
            progression[source].add(target)
    if "G2" not in progression["G1"]:
        add("error", "progression_missing", "G1", "The specification identifies G1 as the G2 prerequisite.")
    remaining = set(progression)
    while remaining:
        roots = {gate for gate in remaining if not progression[gate] & remaining}
        if not roots:
            add("error", "progression_cycle", None, ", ".join(sorted(remaining)))
            break
        remaining -= roots


def validate_pilot(registry, fields, add):
    pilot = registry["g1_pilot"]
    gate = next((record for record in registry["gates"] if record["id"] == "G1"), None)
    if gate is None:
        return
    criteria = {entry["id"] for entry in gate["explicit_definitions"]["criteria"]}
    if {item["criterion"] for item in pilot["field_crosswalk"]} != criteria:
        add("error", "pilot_criteria", "G1", "Pilot criteria do not match the document.")
    for row in pilot["field_crosswalk"]:
        for path in row["paths"]:
            section, _, field = path.partition(".")
            expected = "product" if field.startswith("PIP-") or field == "TRAINING-DETAILS" else "ai_function"
            if field not in fields or section != expected:
                add("error", "pilot_path", "G1", path)
            if field in CONDITIONAL_FIELDS and pilot["conditions"].get(path) != owner_condition(field):
                add("error", "pilot_activation", "G1", path)
    if not pilot["unresolved_owner_decisions"] or pilot["status"] != "draft_for_reviewer":
        add("error", "pilot_review", "G1", "Owner decisions must remain visible.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("registry", "findings"), default="findings")
    args = parser.parse_args()
    try:
        registry = load_registry()
        findings = validate_registry(registry)
    except (OSError, ValueError) as error:
        parser.exit(2, f"Unable to validate gate registry: {error}\n")
    result = registry if args.format == "registry" else {"findings": findings}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(any(item["severity"] == "error" for item in findings))


if __name__ == "__main__":
    raise SystemExit(main())
