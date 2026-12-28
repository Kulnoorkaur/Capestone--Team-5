"""Fictional G1 reviewer-material fixtures and offline validation tests."""

from copy import deepcopy
import json
import unittest

from jsonschema import Draft202012Validator

from reference.audit.traceability import TREES, literal_nodes
from reference.catalog.source_catalog import load_source_catalog
from reference.g1_review.validation import read_json, validate_contract, validate_evidence
from reference.gate_registry.registry import load_registry


class G1ReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registry = load_registry()
        cls.catalog = load_source_catalog()
        cls.nodes = literal_nodes(TREES)

    def setUp(self):
        self.contract = read_json("contract.v1.json")
        self.scope = {
            "product_id": "fictional-imaging-ai", "product_version": "1.0", "software_version": "1.0.4",
            "records": {
                "fictional-product": {"role": "product_profile", "fields": {
                    "product.PIP-001": "Fictional Imaging AI 1.0",
                    "product.PIP-002": "Support image-quality review",
                    "product.PIP-007": ["Radiologist"],
                    "product.PIP-009": "Yes",
                    "product.TRAINING-DETAILS": "Fictional user training",
                    "product.PIP-011": "Adults",
                    "product.PIP-016": ["Hospital"],
                    "product.PIP-020": "Standalone software",
                }},
                "fictional-function": {"role": "ai_function_profile", "fields": {
                    "ai_function.AIF-012": ["Other"],
                    "ai_function.AIF-012-OTHER": "Fictional secondary inspection",
                }},
            },
        }
        paths = ["product.PIP-001", "product.PIP-002", "product.PIP-007", "product.PIP-011",
                 "product.PIP-016", "product.PIP-020", "ai_function.AIF-012"]
        self.records = [self.document(i, path) for i, path in enumerate(paths, 1)]

    def document(self, number, path):
        return {
            "schema_version": 1, "evidence_id": f"fictional-evidence-{number}", "origin": "supporting_document",
            "manufacturer_record_id": "fictional-function" if path.startswith("ai_function.") else "fictional-product",
            **{name: self.scope[name] for name in ("product_id", "product_version", "software_version")},
            "profile_fields": [path], "criteria": [f"G1-C{number:02}"], "gate_evidence_ids": [f"G1-E{number:02}"],
            "document": {"id": "fictional-specification", "title": "Fictional product specification",
                         "type": "controlled_profile", "version": "rev A", "location": f"Section {number}",
                         "access": "referenced"},
            "submitted_on": "2026-01-01",
            "review": {"status": "verified", "role": "Fictional reviewer", "date": "2026-01-02",
                       "findings": ["Record and version linkage noted."]},
            "criterion_assessments": [],
            "issues": [], "reassessment_requirements": [],
        }

    def evidence_findings(self):
        return validate_evidence(self.records, self.scope, self.contract, self.catalog)

    def evidence_codes(self):
        return {item["code"] for item in self.evidence_findings()}

    def contract_codes(self):
        return {item["code"] for item in validate_contract(self.contract, self.registry, self.catalog, self.nodes)}

    def test_complete_structural_fixture_and_draft_contract(self):
        Draft202012Validator.check_schema(read_json("evidence.schema.v1.json"))
        self.assertEqual(self.evidence_findings(), [])
        self.assertEqual(self.contract_codes(), set())
        self.assertEqual(self.contract["approval_status"], "draft_for_reviewer")

    def test_missing_evidence_and_missing_snapshot_version(self):
        self.records.pop()
        del self.scope["software_version"]
        self.assertTrue({"missing_linked_document", "missing_snapshot_identity"} <= self.evidence_codes())

    def test_incorrect_product_and_software_version(self):
        for field in ("product_version", "software_version"):
            with self.subTest(field=field):
                self.records[0][field] = "wrong-version"
                self.assertTrue({"product_scope_mismatch", "missing_linked_document"} <= self.evidence_codes())
                self.records[0][field] = self.scope[field]

    def test_wrong_manufacturer_record_and_field_scope(self):
        self.records[0]["manufacturer_record_id"] = "unknown"
        self.assertIn("unknown_manufacturer_record", self.evidence_codes())
        self.records[0]["manufacturer_record_id"] = "fictional-function"
        self.assertTrue({"manufacturer_record_role_mismatch", "field_record_mismatch"} <= self.evidence_codes())

    def test_uploaded_unreviewed_record_does_not_become_verified(self):
        self.records[0]["document"]["access"] = "uploaded"
        self.records[0]["review"] = {"status": "unreviewed"}
        before = deepcopy(self.records)
        self.assertEqual(self.evidence_codes(), {"evidence_unreviewed"})
        self.assertEqual(before, self.records)

    def test_conflict_retains_both_records_and_review_findings(self):
        second = deepcopy(self.records[0])
        second["evidence_id"] = "fictional-competing-document"
        second["review"]["status"] = "conflicting"
        second["issues"] = [{"kind": "conflicting", "description": "Versioned documents disagree."}]
        second["reassessment_requirements"] = ["Reconcile both controlled versions."]
        self.records.append(second)
        self.assertEqual(self.evidence_codes(), {"evidence_conflicting", "evidence_issue_conflicting"})

    def test_conditional_activation_and_contract_owner_rule(self):
        self.records[2]["profile_fields"].append("product.TRAINING-DETAILS")
        self.assertEqual(self.evidence_findings(), [])
        self.scope["records"]["fictional-product"]["fields"]["product.PIP-009"] = "No"
        self.assertIn("inactive_profile_field", self.evidence_codes())
        training = next(row for row in self.contract["criteria"][2]["input_paths"]
                        if row["path"] == "product.TRAINING-DETAILS")
        training["activation"]["values"] = ["No"]
        self.assertIn("activation_mismatch", self.contract_codes())

    def test_bad_requirement_node_criterion_evidence_and_path(self):
        self.contract["candidate_requirement_ids"].append("HC-CLS-99")
        self.contract["criteria"][1]["context_links"][0]["node_id"] = "HC-D26-99"
        self.contract["criteria"][0]["baseline_evidence_ids"].append("G1-E99")
        self.contract["criteria"][0]["criterion_id"] = "G1-C99"
        self.contract["criteria"][0]["input_paths"][0]["path"] = "product.PIP-999"
        self.assertEqual(self.contract_codes(), {"unknown_requirement", "unknown_decision_node", "unknown_evidence",
                                                "criterion_inventory_mismatch", "unknown_profile_path"})

    def test_approval_cannot_be_implied(self):
        self.contract["approval_status"] = "approved"
        self.assertIn("draft_status_required", self.contract_codes())

    def test_assertion_and_regulatory_source_do_not_replace_product_document(self):
        assertion = self.records[0]
        assertion.pop("document")
        assertion.update(origin="manufacturer_assertion", assertion={
            "statement": "Fictional manufacturer assertion", "location": "Fictional confirmed response",
        })
        source = self.records[1]
        source.pop("document")
        source.update(origin="regulatory_source", regulatory_source={
            "requirement_id": "HC-CLS-01", "source_id": "SRC-HC-01", "location": "Controlled register record",
        })
        self.assertEqual(self.evidence_codes(), {"missing_linked_document"})
        source["regulatory_source"]["source_id"] = "SRC-HC-99"
        self.assertIn("unresolved_regulatory_reference", self.evidence_codes())

    def test_invalid_review_date_missing_document_version_and_determinism(self):
        self.records[0]["review"]["date"] = "2026-02-31"
        self.records[0]["document"].pop("version")
        first = self.evidence_findings()
        self.assertEqual(json.dumps(first), json.dumps(self.evidence_findings()))
        self.assertTrue({"invalid_schema", "missing_linked_document"} <= {item["code"] for item in first})

    def test_conditional_document_only_requested_by_reviewer(self):
        self.assertEqual(self.evidence_findings(), [])
        self.scope["requested_conditional_evidence"] = ["G1-E08"]
        self.assertTrue(any(item["subject"].endswith("/G1-E08") for item in self.evidence_findings()))


if __name__ == "__main__":
    unittest.main()
