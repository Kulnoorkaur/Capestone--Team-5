"""Workbook distribution and scorer round-trip checks with fictional reviews."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook

from evaluation.phase6d.adjudication import test_review
from evaluation.phase6d.adjudication.review import HERE, ReviewError, load_review
from evaluation.phase6d.adjudication.score import score_final
from evaluation.phase6d.adjudication.workbooks import (
    COPY_NAMES, SHEETS, extract_rows, generate_copies, import_completed_workbook, read_workbook,
    template_rows, verify_scorer_input,
)


class WorkbookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.templates = template_rows()
        cls.distribution = HERE / "distribution"

    def test_delivered_copies_are_identical_and_match_blind_csvs(self):
        first, second = (self.distribution / name for name in COPY_NAMES)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        rows = read_workbook(first, self.templates, blank=True, check_format=True)
        self.assertEqual(rows["passages.csv"], self.templates[0])
        self.assertEqual(rows["questions.csv"], self.templates[1])
        self.assertEqual((len(rows["passages.csv"]), len(rows["questions.csv"])), (176, 46))
        verify_scorer_input(rows, self.templates, blank=True)

    def test_generation_does_not_overwrite_reviewer_files(self):
        with TemporaryDirectory() as directory:
            paths = generate_copies(Path(directory))
            self.assertEqual(paths[0].read_bytes(), paths[1].read_bytes())
            with self.assertRaisesRegex(ReviewError, "already exist"):
                generate_copies(Path(directory))

    def test_unexpected_sheet_columns_and_formulas_are_rejected(self):
        path = self.distribution / COPY_NAMES[0]
        for corruption in ("extra_sheet", "extra_column", "formula"):
            with self.subTest(corruption=corruption):
                book = load_workbook(path)
                try:
                    sheet = book["Passage Relevance"]
                    if corruption == "extra_sheet":
                        book.create_sheet("Internal ranking").sheet_state = "hidden"
                    elif corruption == "extra_column":
                        sheet.cell(1, sheet.max_column + 1, "Rank")
                    else:
                        sheet.cell(2, 10, "=1+1")
                    with self.assertRaises(ReviewError):
                        extract_rows(book, self.templates, blank=True, check_format=True)
                finally:
                    book.close()

    def test_duplicate_judgment_is_rejected(self):
        book = load_workbook(BytesIO((self.distribution / COPY_NAMES[0]).read_bytes()))
        try:
            sheet = book["Passage Relevance"]
            sheet.append([cell.value for cell in sheet[2]])
            with self.assertRaisesRegex(ReviewError, "Duplicate"):
                extract_rows(book, self.templates, blank=True, check_format=False)
        finally:
            book.close()

    def test_blank_workbook_cannot_be_imported_as_completed(self):
        with TemporaryDirectory() as directory:
            target = Path(directory) / "review"
            with self.assertRaises(ReviewError):
                import_completed_workbook(self.distribution / COPY_NAMES[0], target)
            self.assertFalse(target.exists())

    def test_fictional_completed_workbook_round_trips_into_actual_scorer(self):
        fixture = test_review.AdjudicationTests()
        fixture.templates = self.templates
        passages, questions = fixture.fixture()
        book = load_workbook(self.distribution / COPY_NAMES[0])
        for data, (title, _, fields, editable, _) in zip((passages, questions), SHEETS, strict=True):
            for row_number, row in enumerate(data, 2):
                for column, field in enumerate(fields + editable, 1):
                    if field in editable and row[field]:
                        value = int(row[field]) if field == "relevance" else row[field]
                        book[title].cell(row_number, column, value)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            edited = root / "fictional-review.xlsx"
            book.save(edited)
            book.close()
            paths = [root / name for name in ("review-a", "review-b", "final")]
            for path in paths:
                import_completed_workbook(edited, path)
            actual = load_review(paths[0], self.templates)
            self.assertEqual(list(actual[0].values()), passages)
            self.assertEqual(list(actual[1].values()), questions)
            result = score_final(self.templates, *paths,
                                 identities=["Fictional A", "Fictional B", "Fictional C"])
            self.assertEqual(set(result["models"]), {"baseline", "candidate"})
            self.assertEqual(result["models"]["baseline"]["overall"]["mrr_at_5"]["denominator"], 28)


if __name__ == "__main__":
    unittest.main()
