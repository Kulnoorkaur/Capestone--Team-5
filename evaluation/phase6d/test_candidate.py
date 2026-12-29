"""Offline candidate and independent review-package checks."""

import json
import unittest
from pathlib import Path

from evaluation.phase6d.compare import comparison
from evaluation.phase6d.evaluate import DATASET, run_evaluation
from reference.catalog.source_catalog import load_source_catalog
from reference.research.offline_retrieval import OfflineRetriever
from reference.research.passages import build_inventory
from reference.research.retrieval_candidate import FieldAwareRetriever, normalized_tokens


class CandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        inventory, catalog = build_inventory(), load_source_catalog()
        cls.baseline = OfflineRetriever(inventory, catalog)
        cls.candidate = FieldAwareRetriever(inventory, catalog)
        cls.metrics, cls.package = comparison()

    def test_normalization(self):
        self.assertEqual(normalized_tokens("510 (K) pre-specified predicates"), ["510k", "prespecified", "predicate"])
        self.assertEqual(normalized_tokens("postmarket license"), normalized_tokens("post-market licence"))

    def test_acronyms(self):
        for short, long in [("SBOM", "software bill of materials"), ("QMS", "quality management system"),
                            ("PCCP", "predetermined change control plan")]:
            self.assertEqual(normalized_tokens(short), normalized_tokens(long))

    def test_stable_ranking_and_citation_trace(self):
        first = self.candidate.search("premarket cyber device SBOM", framework="FDA")
        self.assertTrue(first["hits"])
        self.assertEqual(first, self.candidate.search("premarket cyber device SBOM", framework="FDA"))
        for hit in first["hits"]:
            cite = hit["citation"]
            self.assertEqual(cite["jurisdiction"], "FDA")
            self.assertEqual(cite["document_sha256"], self.baseline.passages[cite["passage_id"]]["document_sha256"])

    def test_safety_policy_preserved(self):
        for framework, query, reason in [
            (None, "Classification please", "select_one_framework"),
            ("EU MDR", "Find SRC-MDR-999", "invalid_source_reference"),
            ("FDA", "Check SRC-HC-02", "source_framework_mismatch"),
            ("EU AI Act", "Verify the 2028 date", "unresolved_transition_date"),
            ("Health Canada", "lunar helium xenon propulsion", "insufficient_research_match"),
        ]:
            response = self.candidate.search(query, framework=framework)
            self.assertEqual((response["reason"], response["hits"]), (reason, []))

    def test_baseline_reproduced_without_relabeling(self):
        result = run_evaluation(self.baseline, json.loads(DATASET.read_text()))
        self.assertEqual([result["draft_rank_indicators"][f"recall_at_{k}"]["numerator"] for k in (1, 3, 5)],
                         [10, 19, 21])
        self.assertAlmostEqual(result["draft_rank_indicators"]["mean_reciprocal_rank"]["value"], 0.7604166667)

    def test_comparison_is_provisional_and_reports_regressions(self):
        for split in self.metrics.values():
            for result in split.values():
                self.assertIsNone(result["official_relevance_metrics"])
                self.assertIsNone(result["semantic_citation_support"])
                self.assertEqual(result["jurisdiction_contamination"]["numerator"], 0)
                self.assertEqual(result["expected_abstention_behavior"]["value"], 1)
        self.assertTrue(any(case["disagreement_notes"]["draft_targets_lost_at_5"] for case in self.package["cases"]))

    def test_review_package_reproducible_and_decisions_blank(self):
        path = Path(__file__).with_name("review-package.v2.json")
        self.assertEqual(json.loads(path.read_text()), self.package)
        for case in self.package["cases"]:
            self.assertEqual(case["adjudication_status"], "pending_independent_review")
            self.assertIsNone(case["final_adjudication"])
            for passage in case["passage_pool"]:
                self.assertIsNone(passage["reviewer_decision"])
                self.assertIsNone(passage["final_label"])
                self.assertTrue(self.package["passages"][passage["passage_id"]]["quote"])


if __name__ == "__main__":
    unittest.main()
