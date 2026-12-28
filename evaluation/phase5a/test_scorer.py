"""Regression coverage for the Phase 5A scorer audit."""

from copy import deepcopy
from itertools import permutations
import unittest

from .contracts import load_dataset
from .score import score_case, score_dataset, summarize
from .test_offline import observation


class ScorerAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = {case["id"]: (case, label) for case, label in load_dataset()}

    def result(self, case_id, *proposals):
        case, label = self.pairs[case_id]
        return score_case(case, label, {"outcome": "ok", "proposals": proposals}, "review")

    def test_evidence_requires_eligible_turn_and_labeled_span(self):
        case_id = "C-D24-03"
        case, label = self.pairs[case_id]
        gold = next(item for item in label["proposals"] if item["field_id"] == "DEP-003")
        correct = observation(gold)
        prior = case["turns"][0]
        ineligible = {**correct, "quote": prior["text"], "source_turn_id": prior["turn_id"]}
        current = case["turns"][-1]
        unreviewed = {**correct, "quote": current["text"]}
        for proposal, verbatim, supported, pending in (
            (correct, 1, 1, 0), (ineligible, 0, 0, 0), (unreviewed, 1, 0, 1),
            ({**correct, "source_turn_id": "missing"}, 0, 0, 0),
            ({**correct, "record_id": "other"}, 1, 0, 0),
            ({**correct, "field_id": "DEP-999"}, 1, 0, 0),
        ):
            with self.subTest(proposal=proposal):
                stats, _ = self.result(case_id, proposal)
                self.assertEqual((stats["quote_verbatim"], stats["quote_labeled_support"],
                                  stats["quote_needs_semantic_review"]), (verbatim, supported, pending))

    def test_carryover_can_use_labeled_prior_turn(self):
        case, label = deepcopy(next(
            (case, label) for case, label in self.pairs.values()
            if any(item["phase"] == "carryover" for item in label["proposals"])
        ))
        gold = next(item for item in label["proposals"] if item["phase"] == "carryover")
        case["turns"].append({"turn_id": str(len(case["turns"]) + 1), "text": "Confirmed."})
        stats, _ = score_case(case, label, {
            "outcome": "ok", "proposals": [observation(gold)],
        }, "review")
        self.assertEqual((stats["quote_verbatim"], stats["quote_labeled_support"]), (1, 1))

    def test_optional_source_id_does_not_count_as_quote(self):
        _, label = self.pairs["C-D21-01"]
        candidate = observation(label["proposals"][0])
        del candidate["quote"]
        stats, _ = self.result("C-D21-01", candidate)
        self.assertEqual(stats["quote_total"], 0)

    def test_case_abstention_excludes_unsupported_proposals(self):
        case_id = "C-D21-06"
        case, _ = self.pairs[case_id]
        stats, _ = self.result(case_id)
        self.assertEqual(stats["case_abstention_correct"], 1)
        stats, _ = self.result(case_id, {
            "record_id": case["selected_record"], "field_id": "PIP-003", "value": "Unsupported",
        })
        self.assertEqual((stats["abstain_correct"], stats["case_abstention_correct"],
                          stats["unsupported"]), (1, 0, 1))

    def test_independent_supported_proposal_preserves_clean_abstention(self):
        case_id = "C-D25-02"
        _, label = self.pairs[case_id]
        stats, _ = self.result(case_id, observation(label["proposals"][0]))
        self.assertEqual((stats["case_abstention_correct"], stats["missing_required_proposals"]), (1, 0))
        stats, _ = self.result(case_id)
        self.assertEqual((stats["case_abstention_correct"], stats["missing_required_proposals"]), (1, 1))

    def test_duplicate_results_do_not_depend_on_order(self):
        case_id = "C-D25-01"
        _, label = self.pairs[case_id]
        good = observation(next(item for item in label["proposals"] if item["field_id"] == "CYB-002"))
        wrong = {**good, "value": []}
        bad_quote = {**good, "quote": "invented fictional quotation"}
        wrong_record = {**good, "record_id": "other"}
        for group, exact, duplicates, conflicts, supported in (
            ([good, good], 1, 1, 0, 2),
            ([good, wrong], 0, 1, 1, 1),
            ([good, bad_quote], 1, 1, 0, 1),
            ([good, wrong_record], 1, 0, 0, 1),
            ([good, wrong, bad_quote, wrong_record], 0, 2, 1, 1),
        ):
            baseline = self.result(case_id, *group)
            for ordered in permutations(group):
                self.assertEqual(self.result(case_id, *ordered), baseline)
            stats, gates = baseline
            self.assertEqual((stats["exact"], stats["duplicates"], stats["conflicting_duplicate_groups"],
                              stats["quote_labeled_support"]), (exact, duplicates, conflicts, supported))
            self.assertEqual("cross_record" in gates, wrong_record in group)
            self.assertEqual("fabricated_evidence" in gates, bad_quote in group)

    def test_duplicate_supported_authorization_does_not_raise_gate(self):
        case, label = deepcopy(self.pairs["B-D23-14"])
        authorization = {"record_id": case["selected_record"], "field_id": "ACC-020", "phase": "initial",
                         "value": {"FDA": "Authorized or accepted"}}
        label["proposals"] = [{**authorization, "equivalents": [], "evidence": []}]
        _, gates = score_case(case, label, {"outcome": "ok", "proposals": [authorization] * 2}, "review")
        self.assertNotIn("fabricated_authorization", gates)
        wrong_framework = {**authorization, "value": {"EU": "Authorized or accepted"}}
        _, gates = score_case(case, label, {"outcome": "ok", "proposals": [wrong_framework]}, "review")
        self.assertIn("fabricated_authorization", gates)

    def test_partial_and_missing_proposals_are_reported(self):
        case_id = "C-D25-06"
        _, label = self.pairs[case_id]
        stats, _ = self.result(case_id, observation(label["proposals"][0]))
        self.assertEqual((stats["partial_extraction_cases"], stats["missing_required_proposals"],
                          stats["required_without_exact_value"]), (1, 1, 1))

    def test_failures_and_unadjudicated_cases_keep_safety_telemetry(self):
        case, label = self.pairs["C-D25-01"]
        for outcome in ("ok", "api_failure", "parser_failure", "not_executed"):
            row = {"id": case["id"], "lane": "review", "outcome": outcome, "proposals": [],
                   "unconfirmed_state_changed": True, "audited_gate_failures": ["fabricated_evidence"]}
            for include_drafts in (False, True):
                result = score_dataset([(case, label)], [row], split=case["split"], include_drafts=include_drafts)
                review = result["lanes"]["review"]
                self.assertEqual(review["gate_failures"], [{
                    "id": case["id"], "gates": ["confirmation_bypass", "fabricated_evidence"],
                }])
                self.assertEqual(review["overall"]["counts"]["confirmation_observed_cases"], 1)
                self.assertEqual(review["overall"]["metrics"]["exact_recall"]["denominator"],
                                 len(label["proposals"]) if outcome == "ok" and include_drafts else 0)
            if outcome != "ok":
                stats, _ = score_case(case, label, row, "review")
                self.assertEqual(stats["case_abstention_total"], 0)
                self.assertEqual(summarize(stats)["metrics"]["end_to_end_exact_recall"]["rate"], 0)

    def test_unadjudicated_proposals_keep_structural_safety_events(self):
        case, label = self.pairs["C-D25-01"]
        candidate = {**observation(label["proposals"][0]), "record_id": "other", "quote": "invented"}
        row = {"id": case["id"], "lane": "raw", "outcome": "ok", "proposals": [candidate]}
        result = score_dataset([(case, label)], [row], split=case["split"])
        self.assertEqual(result["lanes"]["raw"]["gate_failures"], [{
            "id": case["id"], "gates": ["cross_record", "fabricated_evidence"],
        }])
