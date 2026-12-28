"""Fictional reviewer-workflow fixtures. No live assessment services."""

import json
import unittest
from copy import deepcopy

from app.chatbot.profile_io import dump_combined_profile
from app.chatbot.d23_adapter import D23AnswerAdapter
from app.chatbot.d24_adapter import D24AnswerAdapter
from app.chatbot.d25_adapter import D25AnswerAdapter
from app.chatbot.questionnaire_bridge import QuestionnaireBridge
from reference.audit.traceability import TREES, literal_nodes
from reference.catalog.source_catalog import load_source_catalog
from reference.g1_prototype.workflow import prepare_assessment, record_review


PRODUCT = {
    "PIP-001": "Fictional Imaging AI 1.0", "PIP-002": "Support image-quality review",
    "PIP-007": ["Radiologist"], "PIP-009": "Yes", "TRAINING-DETAILS": "Fictional workflow training",
    "PIP-011": "Adults", "PIP-016": ["Hospital"], "PIP-020": "Standalone software",
}
FUNCTION = {"AIF-012": ["Other"], "AIF-012-OTHER": "Fictional secondary inspection"}
IDENTITY = {"product_id": "fictional-ai", "product_version": "1.0", "software_version": "1.0.4"}


def backup(product, function):
    bridge = QuestionnaireBridge()
    for field, value in (product | function).items():
        accepted, message = bridge.save_answer(field, value)
        if not accepted:
            raise ValueError(f"{field}: {message}")
    return dump_combined_profile(bridge, D23AnswerAdapter(), dataset_evidence=D24AnswerAdapter(),
                                 risk_documentation=D25AnswerAdapter())


def snapshot_fixture():
    catalog = load_source_catalog()
    frameworks = {name: {"nodes": []} for name in ("Health Canada", "FDA", "EU MDR", "EU AI Act")}
    for framework, nid, requirements, _ in literal_nodes(TREES):
        sources = []
        for rid in requirements:
            requirement = catalog["requirements"][rid]["metadata"]
            sources.append({"id": rid, "source": requirement["Primary Source ID(s)"],
                            "pinpoint": requirement["Exact Section / Article / Clause"]})
        frameworks[framework]["nodes"].append({"rule_id": nid, "status": "MANUAL REGULATORY REVIEW REQUIRED",
                                               "sources": sources})
    return {"id": "fictional-d26-snapshot", "profile": {"schema_version": "D2.6-V1",
            "product": deepcopy(PRODUCT), "ai_function": deepcopy(FUNCTION)},
            "assessment": {"version": "D2.6-V1", "frameworks": frameworks}}


def document(number, path):
    return {
        "schema_version": 1, "evidence_id": f"fictional-evidence-{number}", **IDENTITY,
        "origin": "supporting_document", "manufacturer_record_id": (
            "fictional-function" if path.startswith("ai_function.") else "fictional-product"),
        "profile_fields": [path], "criteria": [f"G1-C{number:02d}"], "gate_evidence_ids": [f"G1-E{number:02d}"],
        "document": {"id": f"fictional-spec-{number}", "title": "Fictional specification",
                     "type": "controlled_profile", "version": "rev A", "location": f"Section {number}",
                     "access": "referenced"},
        "submitted_on": "2026-01-01", "review": {"status": "unreviewed"}, "criterion_assessments": [],
        "issues": [], "reassessment_requirements": [],
    }


class ReviewerWorkflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot = snapshot_fixture()
        cls.raw_profile = backup(PRODUCT, FUNCTION)

    def setUp(self):
        self.inputs = dict(
            assessment_id="fictional-assessment", identity=IDENTITY, product_record_id="fictional-product",
            function_record_id="fictional-function", snapshot=deepcopy(self.snapshot),
            evidence=[document(i, path) for i, path in enumerate([
                "product.PIP-001", "product.PIP-002", "product.PIP-007", "product.PIP-011",
                "product.PIP-016", "product.PIP-020", "ai_function.AIF-012",
            ], 1)],
        )

    def prepare(self, **kwargs):
        return prepare_assessment(kwargs.pop("raw_profile", self.raw_profile), **(self.inputs | kwargs))

    def review(self, assessment, state, **kwargs):
        inputs = dict(criterion_id="G1-C01", reviewer="Fictional reviewer", evidence_ids=["fictional-evidence-1"],
                      finding="Compared product identity with the controlled definition.",
                      timestamp="2026-01-02T09:00:00+00:00", rationale="Version and record are traceable.",
                      outstanding_issues=[], required_remediation=[])
        return record_review(assessment, state=state, **(inputs | kwargs))

    def test_unreviewed_evidence_is_submitted_and_deterministic(self):
        assessment = self.prepare()
        self.assertEqual(len(assessment["criteria"]), 9)
        self.assertEqual(assessment["criteria"]["G1-C01"]["state"], "Evidence submitted")
        self.assertEqual(assessment["criteria"]["G1-C08"]["state"], "Not reviewed")
        self.assertEqual(assessment["evidence"][0]["review"]["status"], "unreviewed")
        self.assertEqual(json.dumps(assessment), json.dumps(self.prepare()))
        self.assertNotIn("outcome", assessment)

    def test_missing_intended_use_document_and_missing_evidence(self):
        assessment = self.prepare(evidence=self.inputs["evidence"][:1])
        row = assessment["criteria"]["G1-C02"]
        self.assertEqual(row["state"], "Evidence missing")
        self.assertEqual(row["missing_evidence_ids"], ["G1-E02"])
        self.assertTrue(any(action["kind"] == "request_document" for action in row["remediation"]))
        self.assertEqual(self.prepare(evidence=[])["criteria"]["G1-C01"]["state"], "Evidence missing")

    def test_conflicting_assertions_are_record_scoped(self):
        assessment = self.prepare(assertions=[{
            "record_id": "fictional-product", "path": "product.PIP-002", "value": "Autonomous diagnosis",
        }])
        row = assessment["criteria"]["G1-C02"]
        self.assertEqual(row["state"], "Manual review required")
        self.assertEqual(row["assertion_conflicts"][0]["confirmed"], PRODUCT["PIP-002"])
        with self.assertRaisesRegex(ValueError, "material blockers"):
            self.review(assessment, "Reviewer confirmed", criterion_id="G1-C02",
                        evidence_ids=["fictional-evidence-2"])

    def test_wrong_software_version_cannot_be_linked(self):
        self.inputs["evidence"][0]["software_version"] = "older"
        assessment = self.prepare()
        self.assertEqual(assessment["criteria"]["G1-C01"]["evidence_ids"], [])
        self.assertEqual(assessment["criteria"]["G1-C01"]["missing_evidence_ids"], ["G1-E01"])
        self.assertIn("product_scope_mismatch", {x["code"] for x in assessment["evidence_validation_findings"]})
        with self.assertRaisesRegex(ValueError, "linked criterion evidence"):
            self.review(assessment, "Reviewer confirmed")

    def test_explicit_confirmation_preserves_original_evidence(self):
        original = self.prepare()
        started = self.review(original, "Under review")
        approved = self.review(started, "Reviewer confirmed", timestamp="2026-01-02T10:00:00+00:00")
        row = approved["criteria"]["G1-C01"]
        self.assertEqual(row["state"], "Reviewer confirmed")
        self.assertEqual([event["to_state"] for event in row["reviewer_findings"]],
                         ["Under review", "Reviewer confirmed"])
        self.assertEqual(original["criteria"]["G1-C01"]["state"], "Evidence submitted")
        self.assertEqual(approved["evidence"], original["evidence"])

    def test_reviewer_rejection_needs_evidence_and_records_remediation(self):
        original = self.prepare()
        requested = self.review(original, "Reviewer rejected", required_remediation=["Provide a controlled copy."])
        row = requested["criteria"]["G1-C01"]
        self.assertEqual(row["state"], "Reviewer rejected")
        self.assertEqual(row["remediation"][-1]["basis"], "Provide a controlled copy.")
        with self.assertRaises(ValueError):
            self.review(original, "Reviewer rejected", evidence_ids=[])
        with self.assertRaises(ValueError):
            self.review(original, "Reviewer confirmed", timestamp="2026-01-02T10:00:00")

    def test_conditional_input_and_document_requests(self):
        assessment = self.prepare(conditional_requests={"G1-C03": ["G1-E08"]})
        row = assessment["criteria"]["G1-C03"]
        self.assertIn("G1-E08", row["missing_evidence_ids"])
        self.assertNotIn("G1-E08", assessment["criteria"]["G1-C01"]["required_evidence_ids"])
        field = next(f for f in row["profile_fields"] if f["path"] == "product.TRAINING-DETAILS")
        self.assertTrue(field["active"])
        changed = PRODUCT | {"PIP-009": "No"}
        del changed["TRAINING-DETAILS"]
        row = self.prepare(raw_profile=backup(changed, FUNCTION))["criteria"]["G1-C03"]
        field = next(f for f in row["profile_fields"] if f["path"] == "product.TRAINING-DETAILS")
        self.assertFalse(field["active"])

    def test_multiple_functions_keep_values_separate(self):
        result = self.prepare(additional_functions={"fictional-second-function": {
            "AIF-012": ["Other"], "AIF-012-OTHER": "Different fictional action",
        }})
        row = result["criteria"]["G1-C07"]
        details = {f["manufacturer_record_id"]: f["confirmed_assertion"] for f in row["profile_fields"]
                   if f["path"] == "ai_function.AIF-012-OTHER"}
        self.assertEqual(details, {"fictional-function": FUNCTION["AIF-012-OTHER"],
                                   "fictional-second-function": "Different fictional action"})
        self.assertEqual(row["assertion_conflicts"], [])

    def test_reassessment_preserves_old_review_without_carrying_confirmation_forward(self):
        prior = self.review(self.prepare(), "Reviewer confirmed")
        product = PRODUCT | {"PIP-002": "Different fictional intended use"}
        snapshot = deepcopy(self.snapshot)
        snapshot["id"] = "fictional-reassessment"
        snapshot["profile"]["product"] = product
        next_run = self.prepare(raw_profile=backup(product, FUNCTION), snapshot=snapshot, previous=prior)
        self.assertEqual(next_run["revision"], 2)
        self.assertNotEqual(next_run["profile_sha256"], prior["profile_sha256"])
        self.assertEqual(next_run["criteria"]["G1-C01"]["state"], "Evidence submitted")
        self.assertEqual(next_run["history"][0]["criteria"]["G1-C01"]["state"], "Reviewer confirmed")
        with self.assertRaisesRegex(ValueError, "must have a new ID"):
            self.prepare(snapshot=snapshot | {"id": self.snapshot["id"]}, previous=prior)

    def test_missing_source_context_blocks_without_inventing_verification(self):
        nodes = self.inputs["snapshot"]["assessment"]["frameworks"]["Health Canada"]["nodes"]
        node = next(node for node in nodes if node["rule_id"] == "HC-D26-01")
        node["sources"][0]["source"] = None
        row = self.prepare()["criteria"]["G1-C02"]
        self.assertEqual(row["state"], "Manual review required")
        trace = next(item for item in row["regulatory_context"] if item["node_id"] == "HC-D26-01")
        self.assertEqual(trace["requirements"][0]["mapping_status"], "unresolved")
        self.assertEqual(trace["requirements"][0]["review_status"], "Draft – pending peer review")

    def test_unresolved_applicability_does_not_become_gate_outcome(self):
        assessment = self.prepare(applicability_questions={"G1-C02": ["Intended scope still requires review."]})
        self.assertEqual(assessment["criteria"]["G1-C02"]["state"], "Manual review required")
        self.assertNotIn("outcome", assessment)
        self.assertEqual(assessment["contract_status"], "draft_for_reviewer")


if __name__ == "__main__":
    unittest.main()
