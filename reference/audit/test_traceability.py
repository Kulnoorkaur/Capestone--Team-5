"""Deterministic unit and repository baseline checks."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from reference.audit.traceability import (
    ARCHITECTURE, BASELINE, TREES, WORKBOOK, architecture_gates, audit, date_state,
    gate_ids, literal_nodes, workbook_rows,
)


class TraceabilityTests(unittest.TestCase):
    def setUp(self):
        self.requirement = {
            "Requirement ID": "HC-CLS-01", "Framework": "Health Canada", "Primary Source ID(s)": "SRC-HC-01",
            "Exact Section / Article / Clause": "Section 1", "Effective / Transition Date": "Not applicable",
            "Review Status": "Approved for V1", "Product Profile Field ID": "PIP-002",
            "Decision Rule ID": "HC-D26-01", "Related Gate(s)": "G1",
        }
        self.source = {
            "Source ID": "SRC-HC-01", "Framework": "Health Canada", "Source Title": "Example statute",
            "Issuing Authority": "Example authority", "Source Type": "Binding", "Date / Version": "2025",
            "Official URL": "https://example.org/source", "Date Accessed": "2025-01-01",
        }
        self.tables = {"Master Matrix": [(2, self.requirement)], "Source Register": [(2, self.source)],
                       "Unresolved Questions": [], "Review Log": []}
        self.nodes = [("Health Canada", "HC-D26-01", ["HC-CLS-01"], ["G1"])]
        self.gates = [(i + 13, f"G{i}", f"Gate {i}") for i in range(1, 11)]
        self.design = [(gate, label) for _, gate, label in self.gates]

    def report(self, **kwargs):
        return audit(self.tables, self.gates, self.nodes, self.design, baseline=None,
                     evidence_only=kwargs.pop("evidence_only", ()), **kwargs)

    def codes(self, **kwargs):
        return [row["finding_id"].split(":")[0] for row in self.report(**kwargs)["findings"]]

    def test_valid_record_and_trace(self):
        self.assertEqual(self.report()["findings"], [])

    def test_duplicates_and_locations(self):
        self.tables["Master Matrix"].append((3, deepcopy(self.requirement)))
        self.tables["Source Register"].append((4, deepcopy(self.source)))
        duplicate = self.report()["findings"]
        self.assertEqual(len({row["finding_id"] for row in duplicate}), 2)
        self.assertEqual({(row["sheet"], row["row"]) for row in duplicate},
                         {("Master Matrix", 3), ("Source Register", 4)})

    def test_unknown_links_do_not_hide_valid_tokens(self):
        self.requirement["Primary Source ID(s)"] += "; SRC-HC-99, malformed"
        findings = self.report()["findings"]
        self.assertEqual({row["source_id"] for row in findings}, {"SRC-HC-99", "malformed"})
        self.requirement["Primary Source ID(s)"] = None
        self.assertIn("missing-source", self.codes())

    def test_framework_mismatches(self):
        self.source["Framework"] = "FDA"
        self.nodes[0] = ("FDA", "HC-D26-01", ["HC-CLS-01"], ["G1"])
        self.assertEqual(set(self.codes()), {"source-framework", "source-link-framework", "node-framework"})

    def test_pinpoint_and_partial_metadata(self):
        self.requirement["Exact Section / Article / Clause"] = "TBD"
        self.requirement["Product Profile Field ID"] = "TBD – Deliverable 2"
        self.source["Official URL"] = "not stated (paid standard)"
        self.source["Date / Version"] = "Current eCFR"
        self.assertEqual(set(self.codes()), {"missing-pinpoint", "mapping-placeholder",
                                           "source-metadata", "source-version"})

    def test_effective_date_states(self):
        self.assertEqual(date_state(None, "Reviewed", required=True), "required_missing")
        self.assertEqual(date_state(None, "Reviewed", required=False), "not_applicable")
        self.assertEqual(date_state("N/A", "Draft"), "not_applicable")
        self.assertEqual(date_state(None, "Reviewed"), "unknown_applicability")
        self.assertEqual(date_state(None, "Draft"), "not_yet_reviewed")
        self.assertEqual(date_state("2028-08-02 – verify text", "Draft"), "verification_needed")
        self.assertEqual(date_state("2026-01-01", "Draft"), "recorded")
        self.requirement["Effective / Transition Date"] = None
        self.assertIn("date-required-missing", self.codes(date_requirements={"HC-CLS-01": True}))

    def test_broken_nodes_and_evidence_only_promotion(self):
        self.nodes[0][2].append("HC-CLS-99")
        self.requirement["Decision Rule ID"] = "HC-D26-09"
        self.assertEqual(set(self.codes(evidence_only={"HC-CLS-01"})),
                         {"node-requirement", "workbook-node", "evidence-promoted"})

    def test_gate_number_name_and_range(self):
        self.design[8] = ("G9", "Different intended gate")
        self.design[9] = ("G9", "Duplicate number")
        self.assertEqual(self.codes().count("gate-number"), 2)
        self.design[9] = ("G10", "Gate 10")
        self.requirement["Related Gate(s)"] = "G1–G3, G20"
        self.assertEqual(list(gate_ids("G4–G9")), ["G4", "G5", "G6", "G7", "G8", "G9"])
        self.assertEqual(set(self.codes()), {"gate-name", "requirement-gate", "crosswalk-gate-coverage"})

    def test_open_questions_and_unresolved_links(self):
        self.requirement["Unresolved Question ID"] = "UQ-MISSING"
        self.tables["Unresolved Questions"] = [(2, {"Issue ID": "UQ-1", "Status": "Open"})]
        self.assertEqual(set(self.codes()), {"open-question", "unresolved-question-link"})

    def test_extraction_does_not_execute_or_guess(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "tree.py"
            path.write_text('raise AssertionError("never run")\nTREES = {"Health Canada": []}\n')
            self.assertEqual(literal_nodes(path), [])
            path.write_text("TREES = build_from_runtime()\n")
            with self.assertRaises(ValueError):
                literal_nodes(path)

    def test_real_workbook_and_baseline_discrepancy(self):
        tables, gates = workbook_rows(WORKBOOK)
        nodes, design = literal_nodes(TREES), architecture_gates(ARCHITECTURE)
        report = audit(tables, gates, nodes, design)
        self.assertEqual(report["baseline"], BASELINE)
        self.assertEqual(report["severity_counts"].get("error", 0), 0)
        self.assertEqual(len({item["finding_id"] for item in report["findings"]}), len(report["findings"]))
        self.assertIn("gate-name:G9", {item["finding_id"] for item in report["findings"]})
        self.assertIn("baseline:direct", {item["finding_id"] for item in
            audit(tables, gates, nodes, design, baseline={"direct": 62})["findings"]})
