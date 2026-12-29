# Phase 6D-2 retrieval comparison and independent review

Run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.compare
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.compare --format review
PYTHONDONTWRITEBYTECODE=1 python -m unittest evaluation.phase6d.test_candidate -q
```

The baseline cases and scorer are unchanged. The candidate normalizes common regulatory acronyms, spelling and inflection variants, and compound terms in both the corpus and queries. It scores body terms with BM25-style length normalization and adds a smaller heading contribution. A passage must still contain a body match. Both rankers use the same framework filter, evidence provenance, explicit intent, and known conflict and abstention policies. No model is trained and no candidate scoring rule contains a test case or passage ID.

The additional development set has four search questions and three safety cases. The held-out set has eight search questions and six safety cases. Held-out labels and queries were authored after the candidate was frozen and were not used to tune it. Both sets use the same corpus and author, so this split cannot establish independent relevance. No query labels were changed after running the comparison. The 25 original cases retain their original labels. Recall is micro-averaged over annotated targets, and MRR is calculated at depth five. Unjudged retrieved passages are not declared irrelevant. Structural citation integrity checks provenance and exact excerpt text, with no generated legal claims to assess.

## Reviewer workflow

The review package includes all original and expanded cases. Each case pools expected and retrieved passage IDs, with exact text, headings, locations, and document versions in the passage dictionary. Review the question and corpus first, then assess the pooled passages independently. The pools contain draft targets and unjudged passages. Fill the blank reviewer decisions and comments independently before consulting ranker disagreements. Reconcile disagreements, capture alternative or duplicate acceptable passages, and freeze the adjudicated labels before official scoring. No label is independently approved.

The original rank-five misses, full ranks for all 32 targets, and suspected relevance-label issues are listed in `failure-analysis.md`. The ranking candidate is suitable for independent assessment. Legal applicability, official source editions, the FDA PCCP reference conflict, and EU AI Act transition timing remain pending. The candidate is an offline experiment, with no production retrieval changes.
