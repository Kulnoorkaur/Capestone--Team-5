"""Create and import blind reviewer workbooks from the frozen CSV templates."""

import argparse
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import wrap

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from evaluation.phase6d.adjudication.review import (
    CONFIDENCE, HERE, PASSAGE_EDITABLE, PASSAGE_FIELDS, QUESTION_EDITABLE, QUESTION_FIELDS,
    REASONS, ReviewError, load_review, make_package, read_csv, validate_rows, write_csv,
)


SHEETS = (
    ("Passage Relevance", "passages.csv", PASSAGE_FIELDS, PASSAGE_EDITABLE, ("question_id", "passage_id")),
    ("Question Assessment", "questions.csv", QUESTION_FIELDS, QUESTION_EDITABLE, ("question_id",)),
)
COPY_NAMES = ("reviewer_1.xlsx", "reviewer_2.xlsx")
LABELS = {
    "question_id": "Question ID", "framework": "Regulatory framework", "question": "Question text",
    "passage_id": "Passage ID", "passage_text": "Passage text", "document_title": "Document title",
    "document_location": "Document location", "document_version": "Document version",
    "adjudication_status": "Adjudication status", "relevance": "Reviewer relevance label",
    "confidence": "Reviewer confidence", "notes": "Reviewer notes", "group_id": "Evidence group ID",
    "group_mode": "Evidence group mode", "coverage": "Direct evidence coverage",
    "answerability": "Answerable", "evidence_sufficiency": "Evidence sufficient",
    "qualified_review_required": "Qualified review required", "ambiguous": "Ambiguous",
    "action": "Retrieval or abstention", "abstention_reason": "Abstention reason",
}
CHOICES = {
    "relevance": ("0", "1", "2"), "confidence": tuple(sorted(CONFIDENCE)),
    "group_mode": ("any", "all"), "coverage": ("direct_relevance", "no_direct_relevance"),
    "answerability": ("yes", "no"), "evidence_sufficiency": ("yes", "no"),
    "qualified_review_required": ("yes", "no"), "ambiguous": ("yes", "no"),
    "action": ("retrieve", "abstain"), "abstention_reason": tuple(sorted(REASONS)),
}
WIDTHS = {"question_id": 13, "framework": 24, "question": 58, "passage_id": 36, "passage_text": 83,
          "document_title": 38, "document_location": 32, "document_version": 31, "adjudication_status": 28,
          "notes": 50, "abstention_reason": 33}
INSTRUCTIONS = (
    ("Step", "Independent review instructions"),
    ("Before starting", "Review independently. Edit only the highlighted reviewer columns. Preserve the IDs, question text, "
     "passage text, and document information. Passage order was shuffled."),
    ("Relevance", "0 = Not relevant. 1 = Partially relevant. 2 = Directly relevant. Judge the selected framework "
     "and the specific question. Record low, medium, or high confidence."),
    ("Duplicates", "Interchangeable directly relevant passages can share an evidence group ID and mode any. "
     "Enter a note for each member. Leave group cells blank for standalone passages."),
    ("Adjacent evidence", "If two or more adjacent passages jointly provide direct support, give each relevance 2, "
     "a common group ID and mode all, and a note explaining the dependency. Flag essential missing context for the coordinator."),
    ("Question decisions", "Review all questions, even if no passages are shown. Use direct_relevance only when a direct "
     "evidence unit is present. Independently assess answerability, sufficiency, ambiguity, and need for qualified review."),
    ("Abstention", "Choose retrieve for a supported research lookup or abstain if the scope or evidence is unresolved "
     "or the request requires a qualified decision. For abstention, select a reason and explain it in notes."),
    ("Uncertainty and conflicts", "Flag inconsistent statements, unverified editions, unavailable evidence, or legal uncertainty "
     "in your notes. Leave unresolved decisions blank until discussed. Relevance does not establish legal correctness."),
    ("Submit", "Save the completed XLSX in the same format and return it to the coordinator. Do not compare responses with "
     "another reviewer before submission. The coordinator handles unresolved cases."),
)


def table_sheet(sheet, rows, fields, editable):
    sheet.append([LABELS[field] for field in fields])
    sheet.freeze_panes = "A2"
    sheet.row_dimensions[1].height = 31
    for index, field in enumerate(fields, 1):
        letter = get_column_letter(index)
        width = WIDTHS.get(field, 22)
        sheet.column_dimensions[letter].width = width
        cell = sheet.cell(1, index)
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = PatternFill("solid", fgColor="164456")
        cell.alignment = Alignment(wrap_text=True, vertical="center")
        if field in CHOICES:
            validation = DataValidation(type="list", formula1='"' + ",".join(CHOICES[field]) + '"',
                                        allow_blank=True, showErrorMessage=True, errorStyle="stop",
                                        errorTitle="Choose a listed value", error="Use a listed option or leave blank.")
            sheet.add_data_validation(validation)
            validation.add(f"{letter}2:{letter}{len(rows) + 1}")

    for number, row in enumerate(rows, 2):
        line_count = 1
        for index, field in enumerate(fields, 1):
            value = row[field]
            cell = sheet.cell(number, index, value or None)
            if value:
                cell.data_type = "s"  # Preserve literal research text, including any leading equals sign.
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if field in editable:
                cell.fill = PatternFill("solid", fgColor="E5F3F6")
            width = WIDTHS.get(field, 22)
            line_count = max(line_count, sum(len(wrap(line, width=max(12, width - 3))) or 1
                                             for line in value.splitlines()))
        sheet.row_dimensions[number].height = min(408, max(32, 15 * line_count + 5))
    sheet.auto_filter.ref = sheet.dimensions


def template_rows():
    templates = make_package()
    load_review(HERE / "blind", templates, blank=True)
    return templates


def new_workbook():
    template_rows()
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, filename, fields, editable, _ in SHEETS:
        rows = read_csv(HERE / "blind" / filename, fields + editable)
        table_sheet(workbook.create_sheet(title), rows, fields + editable, editable)
    instructions = workbook.create_sheet("Instructions")
    for row in INSTRUCTIONS:
        instructions.append(row)
    instructions.freeze_panes = "A2"
    instructions.column_dimensions["A"].width = 26
    instructions.column_dimensions["B"].width = 100
    for row in instructions.iter_rows():
        instructions.row_dimensions[row[0].row].height = 27 if row[0].row == 1 else 49
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="center")
            if cell.row == 1:
                cell.font = Font(color="FFFFFF", bold=True)
                cell.fill = PatternFill("solid", fgColor="164456")
    return workbook


def extract_rows(workbook, templates, *, blank, check_format):
    names = [title for title, *_ in SHEETS] + ["Instructions"]
    if workbook.sheetnames != names or any(s.sheet_state != "visible" for s in workbook):
        raise ReviewError("Unexpected workbook sheets or hidden content.")
    if tuple(workbook["Instructions"].values) != INSTRUCTIONS:
        raise ReviewError("Instructions differ from the distribution template.")
    rows_by_name = {}
    for index, (title, filename, fields, editable, keys) in enumerate(SHEETS):
        sheet = workbook[title]
        columns = fields + editable
        rows = iter(sheet.iter_rows())
        if tuple(cell.value for cell in next(rows, ())) != tuple(LABELS[field] for field in columns):
            raise ReviewError(f"Unexpected columns in {title}.")
        values = []
        for row in rows:
            if any(cell.data_type == "f" for cell in row):
                raise ReviewError(f"Formulas are prohibited in {title}.")
            values.append({field: "" if cell.value is None else str(cell.value)
                           for field, cell in zip(columns, row, strict=True)})
        validate_rows(values, templates[index], fields, editable, keys, blank=blank)
        if check_format:
            expected = {}
            for i, field in enumerate(columns, 1):
                if field in CHOICES:
                    letter = get_column_letter(i)
                    expected[f"{letter}2:{letter}{len(values) + 1}"] = '"' + ",".join(CHOICES[field]) + '"'
            actual = {str(validation.sqref): validation.formula1 for validation in sheet.data_validations.dataValidation
                      if validation.type == "list" and validation.allow_blank and validation.showErrorMessage}
            if (actual != expected or sheet.freeze_panes != "A2" or sheet.auto_filter.ref != sheet.dimensions
                    or any(dimension.hidden for dimension in sheet.column_dimensions.values())
                    or any(dimension.hidden for dimension in sheet.row_dimensions.values())):
                raise ReviewError(f"Invalid dropdowns or layout for {title}.")
        rows_by_name[filename] = values
    return rows_by_name


def read_workbook(source, templates, *, blank, check_format=False):
    workbook = load_workbook(source, data_only=False, keep_links=False)
    try:
        return extract_rows(workbook, templates, blank=blank, check_format=check_format)
    finally:
        workbook.close()


def write_review_rows(directory, rows):
    for _, filename, fields, editable, _ in SHEETS:
        write_csv(directory / filename, rows[filename], fields + editable)


def verify_scorer_input(rows, templates, *, blank):
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        write_review_rows(folder, rows)
        load_review(folder, templates, blank=blank)


def generate_copies(directory):
    directory.mkdir(parents=True, exist_ok=True)
    paths = [directory / name for name in COPY_NAMES]
    if any(path.exists() for path in paths):
        raise ReviewError("Reviewer copies already exist. Choose an empty output directory.")
    workbook = new_workbook()
    stream = BytesIO()
    workbook.save(stream)
    workbook.close()
    content = stream.getvalue()
    templates = template_rows()
    rows = read_workbook(BytesIO(content), templates, blank=True, check_format=True)
    verify_scorer_input(rows, templates, blank=True)
    for path in paths:
        with path.open("xb") as output:
            output.write(content)
    return paths


def import_completed_workbook(source, destination):
    """Validate completed XLSX cells and emit the scorer's existing CSV pair."""
    templates = template_rows()
    rows = read_workbook(source, templates, blank=False)
    verify_scorer_input(rows, templates, blank=False)
    destination.mkdir(parents=True, exist_ok=False)
    write_review_rows(destination, rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command in ("generate", "verify"):
        commands.add_parser(command).add_argument("directory", type=Path)
    convert = commands.add_parser("import")
    convert.add_argument("workbook", type=Path)
    convert.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            for path in generate_copies(args.directory):
                print(path)
        elif args.command == "verify":
            copies = [(args.directory / name).read_bytes() for name in COPY_NAMES]
            if copies[0] != copies[1]:
                raise ReviewError("Independent blank workbook copies differ.")
            templates = template_rows()
            rows = read_workbook(BytesIO(copies[0]), templates, blank=True, check_format=True)
            verify_scorer_input(rows, templates, blank=True)
            print(f"Identical, blind, blank copies. {len(rows['passages.csv'])} passage rows; "
                  f"{len(rows['questions.csv'])} question rows. CSV round-trip passed.")
        else:
            import_completed_workbook(args.workbook, args.destination)
            print(args.destination)
    except (OSError, ReviewError) as error:
        parser.exit(2, f"Workbook validation failed: {error}\n")


if __name__ == "__main__":
    main()
