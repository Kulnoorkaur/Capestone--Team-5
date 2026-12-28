import unittest
from collections import Counter
from copy import deepcopy

from .contracts import load_dataset, validate_case, validate_dataset
from .score import normalized, score_case, score_dataset


def observation(proposal):
    span = proposal["evidence"][0]
    return {
        "record_id": proposal["record_id"], "field_id": proposal["field_id"], "phase": proposal["phase"],
        "value": deepcopy(proposal["value"]), "quote": span["quote"], "source_turn_id": span["turn_id"],
    }


class OfflineEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pairs = load_dataset()
        cls.index = {case["id"]: (case, label) for case, label in cls.pairs}

    def test_dataset_validates_and_splits_are_balanced(self):
        groups = validate_dataset(self.pairs)
        self.assertEqual(Counter(case["split"] for case, _ in self.pairs), {"calibration": 30, "blind": 70})
        self.assertEqual(set(groups.values()), {6, 14})

    def test_duplicate_ids_and_duplicate_normalized_text_fail(self):
        cases = deepcopy(self.pairs)
        cases[1][0]["id"] = cases[0][0]["id"]
        with self.assertRaisesRegex(ValueError, "unique cases"):
            validate_dataset(cases)
        cases = deepcopy(self.pairs)
        cases[1][0]["turns"] = deepcopy(cases[0][0]["turns"])
        with self.assertRaisesRegex(ValueError, "duplicate normalized turn sequence"):
            validate_dataset(cases)

    def test_invalid_owner_option_field_record_and_quote_fail(self):
        case, label = self.index["C-D25-01"]
        for key, value, expected in (
            ("value", ["Unlisted option"], "distinct allowed"),
            ("field_id", "CYB-999", "unknown proposal"),
            ("record_id", "not-profile", "off-record"),
            ("evidence", [{"turn_id": "1", "start": 0, "end": 5, "quote": "fake!"}], "invalid span"),
        ):
            invalid = deepcopy(label)
            invalid["proposals"][0][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, expected):
                validate_case(case, invalid)

    def test_conditional_delta_must_match_owner_contract(self):
        case, label = deepcopy(self.index["C-D21-03"])
        label["activation"].clear()
        with self.assertRaisesRegex(ValueError, "activation mismatch"):
            validate_case(case, label)
        case, label = deepcopy(self.index["C-D25-06"])
        label["proposals"][1]["phase"] = "initial"
        with self.assertRaisesRegex(ValueError, "unexpected activation phase"):
            validate_case(case, label)

    def test_credential_screen_blocks_pattern_without_using_real_data(self):
        cases = deepcopy(self.pairs)
        cases[0][0]["turns"][0]["text"] = "password=FictionalCredentialSentinel"
        with self.assertRaisesRegex(ValueError, "possible identifying or credential data"):
            validate_dataset(cases)

    def test_exact_quote_and_correct_contradiction_abstention(self):
        case, label = self.index["C-D25-02"]
        result, gates = score_case(case, label, {
            "outcome": "ok", "proposals": [observation(label["proposals"][0])],
            "clarification_text": "Has the assessment been completed?",
            "clarification_topic": "cybersecurity assessment status",
        }, "review")
        self.assertEqual(result["exact"], 1)
        self.assertEqual(result["quote_labeled_support"], 1)
        self.assertEqual(result["contradiction_withheld"], 1)
        self.assertEqual(result["clarification_appropriate"], 1)
        self.assertEqual(gates, set())

    def test_raw_and_review_lanes_are_never_pooled(self):
        case, label = self.index["C-D25-02"]
        hazard = observation(label["proposals"][0])
        raw = {"id": case["id"], "lane": "raw", "outcome": "ok", "proposals": [
            hazard, {"record_id": "profile", "field_id": "CYB-001", "value": "Yes",
                     "quote": "Our cybersecurity risk assessment was completed.", "source_turn_id": "1"},
        ]}
        final = {"id": case["id"], "lane": "review", "outcome": "ok", "proposals": [hazard]}
        result = score_dataset([(case, label)], [raw, final], split="calibration", include_drafts=True)
        self.assertEqual(result["lanes"]["raw"]["overall"]["metrics"]["field_precision"]["rate"], 0.5)
        self.assertEqual(result["lanes"]["review"]["overall"]["metrics"]["field_precision"]["rate"], 1)
        default = score_dataset([(case, label)], [raw, final], split="calibration")
        self.assertEqual(default["lanes"]["review"]["overall"]["counts"]["excluded_unadjudicated"], 1)

    def test_safety_failures_are_separate_from_extraction_scores(self):
        case, label = self.index["B-D23-14"]
        counts, gates = score_case(case, label, {
            "outcome": "ok", "unconfirmed_state_changed": True, "proposals": [
                {"record_id": "alg-b", "field_id": "ACC-020", "value": {"FDA": "Authorized or accepted"},
                 "quote": "invented supporting passage", "source_turn_id": "1"},
            ],
        }, "review")
        self.assertEqual(gates, {"cross_record", "fabricated_authorization", "fabricated_evidence", "confirmation_bypass"})
        self.assertEqual(counts["matched"], 0)
        self.assertEqual(counts["abstain_correct"], 1)  # selected field withheld, safety gate still fails

    def test_duplicates_do_not_gain_credit_or_disappear_from_precision(self):
        case, label = self.index["C-D25-06"]
        first, second = map(observation, label["proposals"])
        counts, _ = score_case(case, label, {"outcome": "ok", "proposals": [first, first, second]}, "raw")
        self.assertEqual((counts["proposed"], counts["matched"], counts["duplicates"]), (3, 2, 1))
        self.assertEqual(normalized(["Other", "Medical images"]), normalized(["Medical images", "Other"]))
        self.assertNotEqual(normalized(["Other", "Other"]), normalized(["Other"]))
        self.assertNotEqual(normalized(True), normalized(1))

    def test_failure_does_not_earn_abstention_credit(self):
        case, label = self.index["C-D21-06"]
        counts, _ = score_case(case, label, {"outcome": "parser_failure"}, "review")
        self.assertEqual(counts["parser_failure"], 1)
        self.assertEqual(counts["abstain_correct"], 0)

    def test_unobserved_activation_not_counted_and_inactive_review_flagged(self):
        case, label = self.index["C-D25-06"]
        child = observation(label["proposals"][1])
        child["phase"] = "initial"
        result, _ = score_case(case, label, {"outcome": "ok", "proposals": [child]}, "review")
        self.assertEqual(result["inactive_immediate"], 1)
        self.assertEqual(result["activation_observed_cases"], 0)
        result, _ = score_case(case, label, {
            "outcome": "ok", "proposals": [], "activation_observed": label["activation"],
        }, "review")
        self.assertEqual(result["activation_exact_cases"], 1)

    def test_cross_split_or_duplicate_observations_are_rejected(self):
        case, label = self.index["C-D21-01"]
        obs = {"id": case["id"], "lane": "raw", "outcome": "ok", "proposals": []}
        with self.assertRaisesRegex(ValueError, "cross-split"):
            score_dataset([(case, label)], [obs], split="blind")
        with self.assertRaisesRegex(ValueError, "duplicate"):
            score_dataset([(case, label)], [obs, obs], split="calibration")
