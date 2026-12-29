"""Fictional review fixtures only. Generated scores never leave temporary tests."""

from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from evaluation.phase6d.adjudication.review import (
    HERE, PASSAGE_EDITABLE, PASSAGE_FIELDS, QUESTION_EDITABLE, QUESTION_FIELDS, ReviewError,
    load_review, make_package, resolve_groups, validate_rows, write_csv,
)
from evaluation.phase6d.adjudication.score import completion_rank, score_final


class AdjudicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.templates = make_package()

    def fixture(self):
        passages, questions, internal = deepcopy(self.templates)
        first_by_question = set()
        for row in passages:
            qid = row["question_id"]
            row["relevance"] = "2" if qid not in first_by_question else "0"
            row["confidence"] = "high"
            first_by_question.add(qid)
        for row in questions:
            qid = row["question_id"]
            has_target = qid in first_by_question
            row.update(coverage="direct_relevance" if has_target else "no_direct_relevance",
                       answerability="yes" if has_target else "no", evidence_sufficiency="yes" if has_target else "no",
                       qualified_review_required="no", ambiguous="no", action="retrieve" if has_target else "abstain",
                       abstention_reason="" if has_target else internal["cases"][qid]["draft_abstention_reason"],
                       confidence="medium", notes="Fictional test disposition.")
        return passages, questions

    def write_fixture(self, directory, passages, questions):
        directory.mkdir()
        write_csv(directory / "passages.csv", passages, PASSAGE_FIELDS + PASSAGE_EDITABLE)
        write_csv(directory / "questions.csv", questions, QUESTION_FIELDS + QUESTION_EDITABLE)
        return directory

    def test_distributed_templates_are_complete_blank_and_deterministic(self):
        self.assertEqual(self.templates, make_package())
        self.assertEqual((len(self.templates[0]), len(self.templates[1])), (176, 46))
        load_review(HERE / "blind", self.templates, blank=True)
        self.assertEqual(json.loads((HERE / "internal/ranking-map.json").read_text()), self.templates[2])

    def validate_passages(self, rows):
        return validate_rows(rows, self.templates[0], PASSAGE_FIELDS, PASSAGE_EDITABLE,
                             ("question_id", "passage_id"), blank=True)

    def test_duplicate_missing_and_unknown_passages(self):
        rows = deepcopy(self.templates[0])
        with self.assertRaisesRegex(ReviewError, "Duplicate"):
            self.validate_passages(rows + [rows[0]])
        with self.assertRaisesRegex(ReviewError, "Missing"):
            self.validate_passages(rows[1:])
        rows[0]["passage_id"] = "unknown"
        with self.assertRaisesRegex(ReviewError, "Unknown"):
            self.validate_passages(rows)

    def test_blindness_leakage_and_prefilled_reviews_are_rejected(self):
        rows = deepcopy(self.templates[0])
        rows[0]["baseline_rank"] = "1"
        with self.assertRaisesRegex(ReviewError, "Unexpected columns"):
            self.validate_passages(rows)
        del rows[0]["baseline_rank"]
        rows[0]["passage_text"] += " Originally candidate rank 1."
        with self.assertRaisesRegex(ReviewError, "leaked"):
            self.validate_passages(rows)
        rows = deepcopy(self.templates[0])
        rows[0]["relevance"] = "2"
        with self.assertRaisesRegex(ReviewError, "blank"):
            self.validate_passages(rows)

    def test_invalid_labels_confidence_and_inconsistent_abstention(self):
        for field, bad in (("relevance", "3"), ("confidence", "likely")):
            with self.subTest(field=field), TemporaryDirectory() as tmp:
                p, q = self.fixture()
                p[0][field] = bad
                path = self.write_fixture(Path(tmp) / "review", p, q)
                with self.assertRaisesRegex(ReviewError, "relevance/confidence"):
                    load_review(path, self.templates)
        with TemporaryDirectory() as tmp:
            p, q = self.fixture()
            row = next(row for row in q if row["action"] == "abstain")
            row["abstention_reason"] = ""
            path = self.write_fixture(Path(tmp) / "review", p, q)
            with self.assertRaisesRegex(ReviewError, "Abstention requires"):
                load_review(path, self.templates)

    def test_duplicate_and_adjacent_units(self):
        rows = {
            ("Q", "doc:hash:b1"): {"relevance": "2", "confidence": "high", "group_mode": "any",
                                  "group_id": "d", "notes": "Equivalent fixture."},
            ("Q", "doc:hash:b2"): {"relevance": "2", "confidence": "high", "group_mode": "any",
                                  "group_id": "d", "notes": "Equivalent fixture."},
        }
        unit, = resolve_groups(rows)["Q"]
        self.assertEqual(completion_rank(unit, ["doc:hash:b2"]), 1)
        for row in rows.values():
            row["group_mode"] = "all"
        unit, = resolve_groups(rows)["Q"]
        self.assertIsNone(completion_rank(unit, ["doc:hash:b2"]))
        self.assertEqual(completion_rank(unit, ["doc:hash:b2", "unrelated", "doc:hash:b1"]), 3)
        rows[("Q", "doc:hash:b9")] = rows.pop(("Q", "doc:hash:b2"))
        with self.assertRaisesRegex(ReviewError, "adjacent"):
            resolve_groups(rows)

    def test_complete_fictional_reviews_score_reproducibly(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = [self.write_fixture(root / name, *self.fixture()) for name in ("first", "second", "final")]
            first = score_final(self.templates, *paths, identities=["Fictional A", "Fictional B", "Fictional C"])
            self.assertEqual(first, score_final(self.templates, *paths,
                                               identities=["Fictional A", "Fictional B", "Fictional C"]))
            self.assertEqual(first["scope"], "adjudicated_review_pool")
            for result in first["models"].values():
                self.assertEqual(result["overall"]["safety_abstentions"]["denominator"], 18)
                self.assertEqual(result["overall"]["mrr_at_5"]["denominator"], 28)
                self.assertIn("EU MDR", result["by_framework"])

    def test_incomplete_reviews_refuse_scores_and_unresolved_differences_refuse_scores(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = self.write_fixture(root / "first", *self.fixture())
            p, q = self.fixture()
            p[0]["relevance"] = ""
            second = self.write_fixture(root / "second", p, q)
            final = self.write_fixture(root / "final", *self.fixture())
            with self.assertRaises(ReviewError):
                score_final(self.templates, first, second, final, identities=["Fictional A", "Fictional B", "Fictional C"])

            p, q = self.fixture()
            next(row for row in p if row["relevance"] == "0")["relevance"] = "1"
            second = self.write_fixture(root / "disagree", p, q)
            with self.assertRaisesRegex(ReviewError, "Final notes must resolve"):
                score_final(self.templates, first, second, final,
                            identities=["Fictional A", "Fictional B", "Fictional C"])
            for row in p:
                row["notes"] = "Fictional adjudication rationale."
            resolved = self.write_fixture(root / "resolved", p, q)
            result = score_final(self.templates, first, second, resolved,
                                 identities=["Fictional A", "Fictional B", "Fictional C"])
            self.assertEqual(len(result["disagreements"]), 1)
            self.assertTrue(result["disagreements"][0]["adjudicator_notes"])


if __name__ == "__main__":
    unittest.main()
