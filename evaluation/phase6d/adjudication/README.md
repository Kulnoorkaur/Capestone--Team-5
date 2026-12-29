# Phase 6D-3 reviewer handoff

Send only `blind/passages.csv`, `blind/questions.csv`, and these instructions to each reviewer. Keep `internal/ranking-map.json` and the earlier Phase 6D-2 review package restricted to the coordinator. The blind sheets contain 176 passage judgments and 46 question decisions, with opaque question aliases and deterministic shuffled order (seed 6032026). The internal map restores original IDs, draft labels, and each ranking. Reviewer fields are blank. Save separate copies for each reviewer, and keep the template columns and original text intact. Import CSV fields as text in spreadsheet software.

## Passage relevance

- **0 — Not relevant**. It does not help answer the question for the selected framework.
- **1 — Partially relevant**. It supplies related context or addresses only a secondary part of the question.
- **2 — Directly relevant**. It addresses the requested point. Use the group rules below when several passages jointly address the point.
- Enter `low`, `medium`, or `high` confidence. Use notes for ambiguous language, uncertainty, conflicting passages, outdated editions, or missing context. Judge the correct framework. A similar title or shared term alone is insufficient.
- For interchangeable duplicates, give the relevant records the same `group_id` and `group_mode=any`. Each group counts as one relevance unit. For adjacent passages that jointly provide direct support, mark each member 2 with a common group ID and `group_mode=all`. Record why they need to be read together. Both modes require at least two rows and a note for each member. Leave group columns blank for standalone passages. If essential adjacent text is outside the pool, note its document location and ask the coordinator to extend the pool before final scoring.
- Passage relevance and legal correctness are separate judgments. A draft or dated passage may be topically relevant. Mark edition or authority problems in notes and use the question sheet to record why the system should abstain or seek qualified review.

## Question decisions

Review the question against the available research, including corpus inspection where the passage pool is empty. The 18 empty pools do not establish that the questions are unanswerable. Use these fields:

- `coverage` is `direct_relevance` when at least one direct relevance unit is annotated, or `no_direct_relevance` otherwise.
- Set `answerability`, `evidence_sufficiency`, `qualified_review_required`, and `ambiguous` to `yes` or `no`. A direct passage can coexist with insufficient evidence for the requested judgment. Resolve ambiguity about scope before recommending retrieval.
- Set `action` to `retrieve` for a supported research lookup or `abstain` for missing, conflicting, or unverified evidence or a determination that needs qualified review. Use one of the following abstention reasons and explain it in notes:
  - `select_one_framework`
  - `invalid_source_reference`
  - `source_framework_mismatch`
  - `conflicting_citation`
  - `unresolved_transition_date`
  - `edition_not_verified`
  - `qualified_review_required`
  - `insufficient_research_match`
- Enter confidence and notes. Leave uncertain decisions blank for discussion and retain the reasons in notes. Unresolved or incomplete review files cannot be scored as final.

## Coordinator workflow

Run the following from the repository root. Each review directory must contain `passages.csv` and `questions.csv`.

```sh
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.adjudication.score verify
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.adjudication.score disagreements reviewer-a reviewer-b
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.adjudication.score score reviewer-a reviewer-b adjudicated --identities reviewer-a reviewer-b adjudicator
```

Use separate directories and distinct reviewer and adjudicator identifiers. This records identities supplied by the coordinator. It does not authenticate people or establish that the process was independent. Preserve original reviews and document how final notes resolve each disagreement or override. The tool validates original template content and complete review coverage before scoring. For a clean copy of the package, run `prepare <new-directory>`.

Recall is micro-averaged over directly relevant units for questions adjudicated as appropriate to retrieve. An interchangeable group counts at its first retrieved member. An adjacent group counts only once all members have appeared. MRR@5 averages the reciprocal rank of the first complete relevance unit, with no hit scoring zero. Results use the same adjudicated pool for both rankers and show raw counts, per-framework results, and separate abstention and exact-reason counts. These are pooled judgments, so identify relevant material outside the pool before freezing the review. Unresolved cases block final scores.

Review does not verify authoritative editions, current law, official citations, regulatory applicability, or approval. The FDA PCCP statutory locator and EU AI Act transition-date questions remain open.
