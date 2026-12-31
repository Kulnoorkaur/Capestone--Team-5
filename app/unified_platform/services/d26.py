"""Import-safe D2.6 projection, evaluation, and export services."""

from collections import defaultdict
from copy import deepcopy
import csv
from dataclasses import dataclass
import io
import json
from pathlib import Path
import re
from uuid import uuid4

from openpyxl import load_workbook

from app.chatbot.profile_io import load_combined_profile, load_confirmed_profile
from app.deliverable_2.integration.export_manifest import export_manifest
from app.deliverable_2.integration.source_metadata import source_metadata_by_framework
from app.deliverable_2.questionnaires.algorithm_change_control import FIELDS as ACC_FIELDS, is_active as acc_is_active
from app.deliverable_3.risk_validation import validate_risk_documentation

DEFAULT_MATRIX_PATH = Path(__file__).resolve().parents[3] / "reference" / "Team5_Regulatory_Requirements_Matrix_V1.xlsx"


# Read the existing, numbered D1.6 requirements, source ID/pinpoint, status and UQs.
def read_matrix(matrix_path=DEFAULT_MATRIX_PATH):
    if not matrix_path.is_file():
        return {}, ["D1.6 master matrix missing: place the populated XLSX in reference/."], []
    wb = load_workbook(matrix_path, read_only=True, data_only=True)
    try:
        if "Master Matrix" not in wb.sheetnames:
            return {}, ["Expected 'Master Matrix' worksheet is missing."], []
        raw = list(wb["Master Matrix"].values)
        if not raw or "Requirement ID" not in raw[0]:
            return {}, ["Master Matrix has no 'Requirement ID' header."], []
        rows = [{str(k).strip(): v for k, v in zip(raw[0], row) if k}
                for row in raw[1:] if row and any(x is not None for x in row)]
        records = {str(r["Requirement ID"]).strip(): r for r in rows
                   if r.get("Requirement ID")}
        issues = []
        if "Unresolved Questions" in wb.sheetnames:
            raw2 = list(wb["Unresolved Questions"].values)
            if raw2:
                issues = [{str(k).strip(): v for k, v in zip(raw2[0], row) if k}
                          for row in raw2[1:] if row and row[0]]
        return records, [], issues
    finally:
        wb.close()


def absent(value):
    if value is None:
        return True
    if isinstance(value, str):
        text = value.strip().lower()
        return not text or text in {"select an option", "unknown", "not established", "tbd", "not sure"} \
            or text.startswith("unknown:") or text.startswith("unknown -") or text.startswith("unknown —")
    if isinstance(value, (list, tuple, set)):
        return not value or all(absent(v) for v in value)
    if isinstance(value, dict):
        return not value or all(absent(v) for v in value.values())
    return False


# Tree mappings use D2.4 section IDs for some owner fields with more specific keys.
DEP_NODE_INPUTS = {
    "DEP-001": ("datasets", "Dataset", ("DEP-001", "dataset_name_version")),
    "DEP-007": ("datasets", "Dataset", ("DEP-007",)),
    "DEP-014": ("datasets", "Dataset", ("DEP-014",)),
    "DEP-019": ("ai_function_versions", "Evaluation", ("DEP-019-versions",)),
    "DEP-020": ("ai_function_versions", "Evaluation", ("DEP-020-metrics",)),
    "DEP-025": ("ai_function_versions", "Evaluation", ("DEP-025",)),
    "DEP-027": ("ai_function_versions", "Evaluation", ("DEP-027",)),
    "DEP-035": ("evidence_documents", "Evidence document", ("document_id",)),
}
SINGLE_RECORD_SECTIONS = {
    "PIP": "product", "AIF": "ai_function", "INT": "integration",
    "RCD": "risk_documentation", "CYB": "risk_documentation",
    "UID": "risk_documentation", "DOC": "risk_documentation",
}
# Differences in these selections affect a node that summarizes the change strategy.
CHANGE_SELECTIONS = {"ACC-008", "ACC-013", "ACC-017", "ACC-019"}


def field_entries(profile, fid):
    """Yield record labels and exact node inputs, including unanswered entries."""
    if fid.startswith("ACC-"):
        algorithms = profile.get("algorithms", [])
        if not algorithms:
            if any(field["id"] == fid and not field["when"] for field in ACC_FIELDS):
                yield "algorithm register", None
        for index, model in enumerate(algorithms, 1):
            answers = model.get("answers", {})
            if acc_is_active(fid, answers):
                label = model.get("record_name") or model.get("algorithm_id")
                record = f"Algorithm {index} ({label})" if label else f"Algorithm {index}"
                yield record, (answers.get(fid) or {}).get("value")
        return

    if fid in DEP_NODE_INPUTS:
        section, label, path = DEP_NODE_INPUTS[fid]
        records = profile.get("dataset_evidence", {}).get(section, [])
        if not records:
            yield f"{label.lower()} register", None
        for index, record in enumerate(records, 1):
            if fid == "DEP-025" and record.get("DEP-025-trigger") != "Yes":
                continue
            value = record
            for key in path:
                value = value.get(key) if isinstance(value, dict) else None
            yield f"{label} {index}", value
        return

    section = SINGLE_RECORD_SECTIONS[fid.split("-", 1)[0]]
    yield None, profile.get(section, {}).get(fid)


def one(profile, fid):
    entries = list(field_entries(profile, fid))
    return entries[0][1] if entries and all(value == entries[0][1] for _, value in entries) else None


def missing_field_entries(profile, fields):
    return {
        fid: records for fid in fields
        if (records := [record for record, value in field_entries(profile, fid) if absent(value)])
    }


def differing_change_entries(profile, fields):
    differences = {}
    for fid in fields:
        if fid in CHANGE_SELECTIONS:
            supplied = [(record, value) for record, value in field_entries(profile, fid)
                        if isinstance(value, str) and not absent(value)]
            if len({value for _, value in supplied}) > 1:
                differences[fid] = supplied
    return differences


def to_csv(rows):
    if not rows:
        return ""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=rows[0].keys(), extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue()


def d23_flags(profile):
    issues = []
    for ix, record in enumerate(profile.get("algorithms", []), 1):
        for problem in record.get("validation_problems", []):
            issues.append({"issue_id": f"D26-ACC-{ix}-{problem['id']}-ANSWER",
                           "framework": "All four", "fields": problem["id"],
                           "reason": problem["problem"],
                           "action": "Correct the D2.3 answer or explain/evidence the gap."})
        for flag in record.get("flags", []):
            if flag["severity"] in ("gap", "blocking"):
                issues.append({"issue_id": f"D26-ACC-{ix}-{flag['flag_id']}",
                               "framework": "All four", "fields": ", ".join(flag["fields"]),
                               "reason": flag["message"],
                               "action": "Resolve with D2.3 owner and regulatory reviewer."})
    return issues


def additional_issues(profile):
    issues = []
    def add(tag, fields, why, action):
        issues.append({"issue_id": "D26-" + tag, "framework": "All four",
                       "fields": ", ".join(fields), "reason": why, "action": action})
    # D2.3 itself performs detailed ACC-008/009 and ACC-020 checks.
    if one(profile, "AIF-005") == "Yes":
        evaluations = profile.get("dataset_evidence", {}).get("ai_function_versions", [])
        if not evaluations or any(
            evaluation.get("DEP-025-trigger") != "No" and absent(evaluation.get("DEP-025"))
            for evaluation in evaluations
        ):
            add("GENERATED-IMAGE-EVIDENCE", ["AIF-005", "DEP-025"],
                "Image generation/modification is claimed but supporting evidence is absent.",
                "Record generated-image performance evidence and limitations in D2.4.")
    datasets = (profile.get("dataset_evidence") or {}).get("datasets", [])
    if not datasets:
        add("DATASET-EMPTY", ["DEP-001"], "No dataset record found.",
            "Complete at least one dataset inventory; identify dataset role and version.")
    if any(value in ("Yes", "Sometimes") for _, value in field_entries(profile, "ACC-017")):
        add("CHANGE-INTENDED-USE", ["ACC-017", "PIP-002", "AIF-010"],
            "A planned model change may change intended use, population, outputs or claims.",
            "Update D2.1/D2.2 and reassess each framework separately.")
    return issues


def suggested_branch(profile, framework, rule):
    """Return only a review branch, never an automatic class or pathway."""
    rid = rule["rule_id"]
    branches = rule["branches"]
    # The alternatives are documented, but one path cannot be legally confirmed
    # without device-specific assessment. We flag the preliminary fact pattern.
    if rid in {"HC-D26-04", "FDA-D26-04", "MDR-D26-05", "AIA-D26-05"}:
        if one(profile, "ACC-013") == "Yes":
            return "Planned change identified — review the documented change alternatives for this framework."
        return "No planned change reported — verify version and lifecycle documentation."
    if rid in {"HC-D26-01", "FDA-D26-01"}:
        image_inputs = one(profile, "AIF-001")
        if isinstance(image_inputs, list) and "Medical images" in image_inputs:
            return "Medical-image processing reported — evaluate device status and CDS exclusions; " + branches[0]
    if rid == "AIA-D26-02":
        return "Article 6(1) Annex I + third-party conformity test requires expert confirmation; " + branches[0]
    return "Potential review branch (not a finding): " + branches[0]


def load_chatbot_import(raw):
    try:
        envelope = json.loads(raw)
    except (ValueError, RecursionError):
        return load_confirmed_profile(raw)  # Use the shared loader's diagnostic.
    if not isinstance(envelope, dict) or not {"schema", "version", "algorithms"} & envelope.keys():
        return load_confirmed_profile(raw)

    profile = load_combined_profile(raw, allow_d24=True, allow_d25=True)
    algorithms = []
    for algorithm_id in profile.algorithms.algorithm_ids:
        identity = profile.algorithms.get_algorithm(algorithm_id)
        record = profile.algorithms.build_record(algorithm_id)
        algorithms.append({
            **record, "algorithm_id": algorithm_id,
            "name": identity["name"], "version": identity["version"],
        })
    imported = {
        "product": profile.bridge.get_questionnaire_answers("D2.1"),
        "ai_function": profile.bridge.get_questionnaire_answers("D2.2"),
        "algorithms": algorithms,
    }
    if profile.dataset_evidence is not None:
        imported["dataset_evidence"] = profile.dataset_evidence.native_profile()
        imported["dataset_findings"] = profile.dataset_evidence.validate()
    if profile.risk_documentation is not None:
        imported["risk_documentation"] = profile.risk_documentation.get_answers()
    return imported


@dataclass(frozen=True)
class AssessmentSnapshot:
    run_id: str
    profile: dict
    result: dict


def prepare_snapshot(profile, evaluate, *, run_id=None):
    """Evaluate a detached copy once and assign the run a unique identity."""
    snapshot = deepcopy(profile)
    result = evaluate(snapshot)
    return AssessmentSnapshot(str(uuid4()) if run_id is None else run_id, snapshot, result)


def assessment_inputs_changed(assessed_profile, active_profile):
    """Preserve the existing structural comparison for the selected inputs."""
    return assessed_profile != active_profile


@dataclass(frozen=True)
class AssessmentExports:
    profile_json: str
    assessment_json: str
    dictionary_csv: str
    crosswalk_csv: str
    source_metadata: dict

    def manifest_json(self, run_id, *, software_version=None):
        manifest = export_manifest(
            run_id, self.profile_json.encode("utf-8"), self.assessment_json.encode("utf-8"),
            software_version=software_version,
        )
        return json.dumps(manifest, indent=2)


class D26AssessmentService:
    """Run the existing assessment and serialization with the canonical definitions."""

    def __init__(self, trees, field_labels, disclaimer):
        self.trees = trees
        self.field_labels = field_labels
        self.disclaimer = disclaimer

    def data_dictionary(self):
        out = []
        group_by_prefix = {"PIP": "D2.1", "AIF": "D2.2", "ACC": "D2.3",
                           "DEP": "D2.4", "RCD": "D2.5", "CYB": "D2.5",
                           "UID": "D2.5", "DOC": "D2.5", "INT": "D2.6 (proposed)"}
        rules_for = defaultdict(set)
        for fw, rules in self.trees.items():
            for rule in rules:
                for fid in rule["field_ids"]:
                    rules_for[fid].add(rule["rule_id"])
        for fid, name in sorted(self.field_labels.items()):
            out.append({"field_id": fid, "label": name,
                        "owner_section": group_by_prefix.get(fid.split("-")[0], "Review"),
                        "direct_tree_rules": "; ".join(sorted(rules_for[fid])),
                        "change_status": "Proposed; team approval required" if fid.startswith("INT-")
                                         else "Original team field ID"})
        return out


    def crosswalk(self, requirements):
        """All 84 matrix rows retained; non-tree records remain evidence/gate checks."""
        by_req = defaultdict(list)
        by_fields = defaultdict(set)
        for fw, rules in self.trees.items():
            for rule in rules:
                for req in rule["requirement_ids"]:
                    by_req[req].append(rule["rule_id"])
                    by_fields[req].update(rule["field_ids"])
        out = []
        for rid, r in requirements.items():
            out.append({
                "requirement_id": rid,
                "framework": r.get("Framework") or "",
                "requirement_type": r.get("Requirement Type") or "",
                "source_ids": r.get("Primary Source ID(s)") or "",
                "source_pinpoint": r.get("Exact Section / Article / Clause") or "",
                "related_gates": r.get("Related Gate(s)") or "",
                "profile_field_ids": "; ".join(sorted(by_fields[rid])),
                "decision_rule_ids": "; ".join(by_req[rid]),
                "mapping_status": "Direct D2.6 tree node" if by_req[rid]
                                  else "Evidence-only / gate mapping; manual linkage review",
                "review_status": r.get("Review Status") or "",
                "unresolved_question_id": r.get("Unresolved Question ID") or "",
            })
        return out


    def assess(self, profile, requirements, matrix_warnings, matrix_questions):
        global_issues = d23_flags(profile) + additional_issues(profile)
        results = {}
        issue_rows = list(global_issues)
        issue_rows.extend(
            {"issue_id": f"D26-D25-{finding['field_id']}-{finding['type']}",
             "framework": "D2.5 advisory", "fields": finding["field_id"],
             "reason": finding["issue"],
             "action": "Review the D2.5 answer. This advisory does not determine a node outcome."}
            for finding in validate_risk_documentation(profile.get("risk_documentation", {}))
        )
        for fw, rules in self.trees.items():
            output = []
            for rule in rules:
                missing = missing_field_entries(profile, rule["field_ids"])
                differences = differing_change_entries(profile, rule["field_ids"])
                mapped = [requirements.get(rid) for rid in rule["requirement_ids"]]
                missing_reqs = [rid for rid, record in zip(rule["requirement_ids"], mapped)
                                if not record]
                missing_sources = [rid for rid, record in zip(rule["requirement_ids"], mapped)
                                   if record and (not record.get("Primary Source ID(s)")
                                                  or not record.get("Exact Section / Article / Clause"))]
                linked_issues = [x for x in global_issues
                                 if set(re.findall(r"[A-Z]{3}-\d{3}", x["fields"])) & set(rule["field_ids"])]
                problems = bool(missing or differences or missing_reqs or missing_sources or linked_issues or matrix_warnings)
                if problems:
                    outcome = "MANUAL REGULATORY REVIEW REQUIRED"
                    branch = rule["branches"][-1]  # tree's unresolved branch
                else:
                    outcome = "PROVISIONAL FACT PATTERN — QUALIFIED REVIEW REQUIRED"
                    branch = suggested_branch(profile, fw, rule)
                for fid, records in missing.items():
                    scope = f" Affected records: {', '.join(record for record in records if record)}." if any(records) else ""
                    issue_rows.append({"issue_id": f"{rule['rule_id']}-{fid}-GAP",
                                       "framework": fw, "fields": fid,
                                       "reason": "Missing or Unknown fact for this decision node." + scope,
                                       "action": "Enter accurate fact, explanation and product evidence."})
                for fid, entries in differences.items():
                    inputs = "; ".join(f"{record}: {value}" for record, value in entries)
                    issue_rows.append({"issue_id": f"{rule['rule_id']}-{fid}-DIFFERS",
                                       "framework": fw, "fields": fid,
                                       "reason": f"Recorded selections differ across algorithms: {inputs}.",
                                       "action": "Review each algorithm separately before choosing a product-level branch."})
                for rid in missing_reqs + missing_sources:
                    issue_rows.append({"issue_id": f"{rule['rule_id']}-{rid}-SOURCE",
                                       "framework": fw, "fields": "",
                                       "reason": "D1.6 requirement missing or lacks source/pinpoint.",
                                       "action": "Check and peer-review the 1.6 matrix record."})
                output.append({"rule_id": rule["rule_id"], "question": rule["question"],
                               "status": outcome, "selected_branch": branch,
                               "all_documented_branches": rule["branches"],
                               "field_ids": rule["field_ids"], "requirement_ids": rule["requirement_ids"],
                               "gate_ids": rule["gate_ids"], "missing_fields": list(missing),
                               "sources": [{"id": rid,
                                            "source": (r or {}).get("Primary Source ID(s)"),
                                            "pinpoint": (r or {}).get("Exact Section / Article / Clause"),
                                            "review_status": (r or {}).get("Review Status"),
                                            "unresolved_question": (r or {}).get("Unresolved Question ID")}
                                           for rid, r in zip(rule["requirement_ids"], mapped)],
                               "assumptions": ["Entered facts accurately represent developer's intended use.",
                                               "Matrix citations, dates, applicability and source hierarchy require review."],
                               "next_action": "Resolve the gaps and document an expert-reviewed jurisdiction-specific rationale."})
            results[fw] = {"outcome": "MANUAL REGULATORY REVIEW REQUIRED" if any(
                n["status"] == "MANUAL REGULATORY REVIEW REQUIRED" for n in output)
                           else "PROVISIONAL REVIEW ONLY", "nodes": output}
        return {"version": "D2.6-V1", "disclaimer": self.disclaimer,
                "frameworks": results, "issue_log": issue_rows,
                "matrix_warnings": matrix_warnings,
                "matrix_questions_from_d1_6": matrix_questions,
                "matrix_requirement_count": len(requirements),
                "dictionary_count": len(self.field_labels)}

    def build_exports(self, profile, result, requirements, *, catalog=None):
        requirement_rows = self.crosswalk(requirements)
        metadata = {}
        export_result = result
        if catalog is not None:
            metadata = source_metadata_by_framework(result, requirement_rows, catalog)
            export_result = {**result, "source_metadata": metadata}
        return AssessmentExports(
            profile_json=json.dumps(profile, indent=2, default=str),
            assessment_json=json.dumps(export_result, indent=2, default=str),
            dictionary_csv=to_csv(self.data_dictionary()),
            crosswalk_csv=to_csv(requirement_rows),
            source_metadata=metadata,
        )


def assessment_service():
    """Get the service bound to the literals kept at the D2.6 entry point."""
    from app.deliverable_2.integration.run_integrated_profile import ASSESSMENT_SERVICE

    return ASSESSMENT_SERVICE
