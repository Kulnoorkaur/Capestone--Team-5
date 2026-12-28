# Phase 6B-1 offline regulatory traceability audit

Run from the repository root with the project's existing `openpyxl` dependency.

```sh
PYTHONDONTWRITEBYTECODE=1 python -m reference.audit.traceability
PYTHONDONTWRITEBYTECODE=1 python -m reference.audit.traceability --format json
PYTHONDONTWRITEBYTECODE=1 python -m unittest reference.audit.test_traceability -q
```

The CLI writes to standard output. Exit codes are 0 for a completed audit without structural errors, 1 for a completed audit with structural errors, and 2 for an unreadable or incompatible input. Findings are ordered by stable ID. Workbook findings include physical worksheet row numbers. Findings for source code or the architecture alone have no corresponding workbook row.

## Input contracts

The workbook loader opens `Master Matrix`, `Source Register`, `Unresolved Questions`, and `Review Log` using the exact consumed headers declared in `traceability.py`. The Overview gate table starts below a separate header. The current identifiers, references, dates, review statuses, and gate definitions are text cells or blanks. Source and requirement identifiers are checked as text. Date cells are interpreted as recorded metadata, with no parsing of legal applicability or operating dates from narrative text.

D2.6 is read as Python syntax. Only the literal `TREES` declaration and its literal `node(...)` arguments are accepted. No app or Streamlit code is imported. Direct linkage follows the existing crosswalk's requirement membership rule. The baseline records the 21 currently evidence-only IDs so that a swap with a direct requirement remains detectable even if the total count stays the same. Gate ranges such as `G4–G9` are expanded. Differences in wording outside the already identified G9/G10 conflicts are advisory. The checker does not decide whether those names are semantically equivalent.

## Review policy

- A blank date on a draft row is treated as not yet reviewed. A blank on a reviewed row without applicability data is classified as unknown applicability. An explicit not-applicable value is recorded separately. The audit function accepts explicit owner-provided date requirements keyed by requirement ID. A required-but-blank finding depends on that policy, which the current workbook does not provide.
- A URL check verifies that metadata contains a web URL. No documents or paid standards are downloaded, and URL availability and authority are not verified. Rolling editions and unresolved or secondary version notes are flagged for review.
- A listed unresolved question and a reference to an issue ID missing from the current issue log are different findings. Missing links may belong to separate research packages. Gate coverage differences between D1.6 and D2.6 are also advisory when the gate itself is defined.
- The generated reports are repository audit evidence. They do not validate regulatory claims, approve a workbook row, or alter D2.6 outcomes.

The baseline Markdown and JSON were generated using the CLI against the unmodified workbook and current D2.6 sources.
