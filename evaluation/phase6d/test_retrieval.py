"""Offline ranking, provenance, and abstention checks."""

from copy import deepcopy
import json
import unittest

from evaluation.phase6d.evaluate import DATASET, run_evaluation
from reference.catalog.source_catalog import load_source_catalog
from reference.research.offline_retrieval import OfflineRetriever
from reference.research.passages import FRAMEWORKS, build_inventory


class OfflineRetrievalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = json.loads(DATASET.read_text(encoding="utf-8"))
        cls.retriever = OfflineRetriever(build_inventory(), load_source_catalog())

    def test_scoped_hits_and_candidate_labels_across_all_frameworks(self):
        seen = set()
        candidates = 0
        for case in self.dataset["cases"]:
            if case["expected_reason"]:
                continue
            fw = case["framework"]
            seen.add(fw)
            result = self.retriever.search(case["question"], framework=fw)
            self.assertTrue(result["hits"], case["id"])
            for hit in result["hits"]:
                self.assertEqual(hit["citation"]["jurisdiction"], fw)
                self.assertEqual(hit["citation"]["authority_type"], "team_authored_secondary_research")
                self.assertEqual(hit["crosswalk"]["reviewer_approved_mappings"], [])
                self.assertEqual(hit["review_status"], "unverified_team_research")
                candidates += bool(hit["crosswalk"]["candidate_requirement_ids"])
            self.assertTrue(result["qualified_review_required"])
        self.assertEqual(seen, set(FRAMEWORKS))
        self.assertGreater(candidates, 0)

    def test_abstentions_include_missing_ambiguous_and_invalid_requests(self):
        for case in self.dataset["cases"]:
            if not case["expected_reason"]:
                continue
            with self.subTest(case=case["id"]):
                result = self.retriever.search(case["question"], framework=case["framework"], intent=case["intent"])
                self.assertEqual((result["status"], result["reason"], result["hits"]),
                                 ("abstained", case["expected_reason"], []))
                self.assertTrue(result["qualified_review_required"])

    def test_conflicting_and_unverified_authorities_do_not_become_citations(self):
        pccp = self.retriever.search("Verify 360e-3 against 360e-4", framework="FDA")
        self.assertEqual(pccp["source_questions"][0]["id"], "FDA-PCCP-LOCATOR")
        transition = self.retriever.search("Verify the 2028 date", framework="EU AI Act")
        self.assertEqual(transition["source_questions"][0]["id"], "UQ-1.4-03")
        current = self.retriever.search("Check the current consolidated edition", framework="EU MDR",
                                        intent="current_edition")
        for result in (pccp, transition, current):
            self.assertEqual(result["status"], "abstained")
            self.assertEqual(result["hits"], [])

    def test_citation_integrity_rejects_forged_quote_version_and_off_list_passages(self):
        result = self.retriever.search("Rule 11 consequences of incorrect output", framework="EU MDR")
        ids = {hit["citation"]["passage_id"] for hit in result["hits"]}
        self.assertGreater(len(ids), 0)
        self.assertEqual(self.retriever.unsupported_citations(result, ranked_ids=ids), [])
        for key, value in (("quote", "Invented"), ("document_version", {}), ("passage_id", "unknown")):
            invalid = deepcopy(result)
            invalid["hits"][0]["citation"][key] = value
            self.assertEqual(len(self.retriever.unsupported_citations(invalid, ranked_ids=ids)), 1)
        self.assertEqual(len(self.retriever.unsupported_citations(result, ranked_ids=set())), len(ids))

    def test_repeat_ranking_stable_passage_ids_and_draft_metrics_only(self):
        first = run_evaluation(self.retriever, self.dataset)
        self.assertEqual(first, run_evaluation(self.retriever, self.dataset))
        self.assertEqual(first["deterministic_results"]["numerator"], len(self.dataset["cases"]))
        self.assertEqual(first["jurisdiction_contamination"]["numerator"], 0)
        self.assertEqual(first["structurally_unsupported_citations"]["numerator"], 0)
        self.assertEqual(first["version_traceability"]["value"], 1.0)
        self.assertIsNone(first["official_relevance_metrics"])
        self.assertIsNone(first["semantic_citation_support"])

    def test_invalid_and_cross_framework_source_ids_fail_even_with_good_topic_words(self):
        for source, reason in (("SRC-FDA-WRONG", "invalid_source_reference"),
                               ("SRC-FDA-999", "invalid_source_reference"),
                               ("SRC-HC-02", "source_framework_mismatch")):
            result = self.retriever.search(f"{source} cybersecurity threat model", framework="FDA")
            self.assertEqual(result["reason"], reason)
            self.assertFalse(result["hits"])


if __name__ == "__main__":
    unittest.main()
