"""Offline gate-registry tests. No manufacturer gate decisions are computed."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from app.chatbot.questionnaire_bridge import QuestionnaireBridge
from reference.gate_registry.registry import GATE_IDS, load_registry, validate_registry


class RegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = load_registry()

    def setUp(self):
        self.registry = deepcopy(self.original)

    def codes(self, severity="error"):
        return {x["code"] for x in validate_registry(self.registry) if x["severity"] == severity}

    def test_inventory_and_determinism(self):
        self.assertEqual([gate["id"] for gate in self.registry["gates"]], list(GATE_IDS))
        self.assertEqual(len(self.registry["documents"]), 9)
        self.assertEqual(sum(len(g["explicit_definitions"]["criteria"]) for g in self.registry["gates"]), 119)
        self.assertEqual(self.codes(), set())
        self.assertEqual(json.dumps(self.registry), json.dumps(load_registry()))

    def test_missing_and_duplicate_gate(self):
        self.registry["gates"][-1] = deepcopy(self.registry["gates"][0])
        findings = [x for x in validate_registry(self.registry) if x["code"] == "gate_inventory"]
        self.assertEqual({x["gate"] for x in findings}, {"G1", "G10"})

    def test_document_hash_guard(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            first = self.registry["documents"][0]["path"]
            path = root / first
            path.parent.mkdir(parents=True)
            path.write_bytes(b"changed fixture")
            with self.assertRaisesRegex(ValueError, "Document checksum mismatch"):
                load_registry(root)
        self.registry["documents"][0]["sha256"] = "0" * 64
        self.assertIn("document_checksum", self.codes())

    def test_invalid_references_and_duplicate_criterion(self):
        gate = self.registry["gates"][0]
        gate["profile_field_references"].append("PIP-999")
        gate["requirement_references"].append("FDA-APP-99")
        gate["decision_node_references"].append("HC-D26-99")
        criteria = gate["explicit_definitions"]["criteria"]
        criteria.append(deepcopy(criteria[0]))
        self.assertEqual(self.codes(), {"unknown_field", "unknown_requirement", "unknown_node", "definition_id"})

    def test_framework_mismatch(self):
        with patch("reference.gate_registry.registry.literal_nodes",
                   return_value=[("FDA", "HC-D26-01", ["HC-CLS-01"], [])]):
            self.assertIn("node_framework", self.codes())

    def test_invalid_dependency_and_progression_cycle(self):
        edges = self.registry["proposed_interpretations"]
        edges.append({"from": "G2", "to": "G1", "kind": "progression", "basis": "test"})
        edges.append({"from": "G3", "to": "G99", "kind": "reassessment", "basis": "test"})
        self.assertEqual(self.codes(), {"invalid_dependency", "progression_cycle"})
        edges.pop()
        edges[-1]["kind"] = "reassessment"
        self.assertEqual(self.codes(), set())

    def test_draft_status_and_g9_g10_conflicts(self):
        self.assertIn("canonical_architecture_conflict", self.codes("review"))
        self.registry["gates"][3]["approval_status"] = "approved"
        self.registry["gates"][-1]["title"] = "Documentation completeness and traceability"
        self.assertEqual(self.codes(), {"draft_status", "canonical_title"})

    def test_unresolved_and_unnumbered_definitions_visible(self):
        self.assertTrue({"section_field_mapping", "issue_not_in_workbook", "unnumbered_definition"} <=
                        self.codes("review"))
        self.assertEqual(self.registry["gates"][1]["explicit_definitions"]["outputs"], [])
        self.assertIn("Record element", json.dumps(self.registry["gates"][1]["document_sections"]["11"]))

    def test_g1_conditions_match_owner_activation(self):
        for path, condition in self.registry["g1_pilot"]["conditions"].items():
            with self.subTest(path=path):
                section, field = path.split(".")
                questionnaire = "D2.1" if section == "product" else "D2.2"
                bridge = QuestionnaireBridge()
                self.assertNotIn(field, bridge.get_active_conditional_fields(questionnaire))
                for option in condition["values"]:
                    bridge.answers[condition["parent"]] = [option] if condition["operator"] == "contains_any" else option
                    self.assertIn(field, bridge.get_active_conditional_fields(questionnaire))
        rules = self.registry["g1_pilot"]["conditions"]
        rules["product.TRAINING-DETAILS"]["values"] = ["No"]
        self.assertIn("pilot_activation", self.codes())


if __name__ == "__main__":
    unittest.main()
