# Phase 6D-4 workbook handoff

Send `distribution/reviewer_1.xlsx` and `distribution/reviewer_2.xlsx` individually to the two reviewers. Each copy contains the same frozen blind questions and passage pool, with an Instructions tab. Keep `internal/ranking-map.json` and earlier evaluation outputs with the coordinator. Do not distribute those files to reviewers.

Reviewers should edit the highlighted columns and return their own XLSX. Leave unresolved decisions blank with notes for discussion. Do not insert columns, change immutable text, or add sheets. The Excel dropdowns support data entry. The coordinator's import applies the full offline validator, including completeness, grouping, and question-level abstention consistency.

## Coordinator commands

From the repository root, verify the shipped copies:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.adjudication.workbooks verify evaluation/phase6d/adjudication/distribution
```

To make fresh blank copies into a separate folder:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.adjudication.workbooks generate /tmp/new-reviewer-copies
```

To convert an independently completed workbook to the existing scorer input, specify a new destination directory:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.adjudication.workbooks import returned-reviewer-1.xlsx /tmp/reviewer-1-csv
```

Repeat the import for the other reviewer and the coordinator's final adjudication. Follow the existing [scorer instructions](README.md) for comparing reviewer judgments and scoring. The importer rejects blank or incomplete submissions instead of producing misleading scorer data. It never changes the frozen CSVs or overwrites an existing export directory.
