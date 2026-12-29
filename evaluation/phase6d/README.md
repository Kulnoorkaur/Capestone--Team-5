# Phase 6D offline regulatory retrieval evaluation

Run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 python -m evaluation.phase6d.evaluate
PYTHONDONTWRITEBYTECODE=1 python -m unittest evaluation.phase6d.test_retrieval -q
```

The corpus consists of the manifest's four jurisdictional secondary research documents. The local BM25 ranker indexes passage bodies separately for each framework, uses a minimum token-coverage threshold, and breaks score ties by stable passage ID. The response carries verbatim research excerpts, document identity and version, checksum, and the physical DOCX location. There is no embedding download or generation step. The prototype has no production caller.

The API accepts one canonical framework and an intent. Use `legal_conclusion` for a request for a legal determination and `current_edition` for authoritative currency checks. Both abstain. The default `research_lookup` returns research excerpts only. The prototype does not classify arbitrary requests by intent. Known FDA PCCP locator conflicts and the EU AI Act transition-date uncertainty return specific abstentions when directly queried and remain flagged when relevant passages surface. These are targeted safeguards, not general conflict detection. Source editions remain unverified. A URL match or candidate crosswalk does not prove a claim, and the prototype cannot grant authorization or clearance.

## Dataset and metrics

`cases.v1.json` holds 16 fictional research questions, four per framework, and nine abstention scenarios. The 32 draft relevant passage IDs were selected by reading passage content before running the ranker. These are author annotations with incomplete relevance judgments and no independent adjudication. The evaluator checks that the IDs exist in the intended framework. Official relevance and semantic support metrics remain unset.

Draft Recall@k is micro-averaged over the 32 annotated passage targets. Draft MRR at depth five averages the reciprocal rank of the first annotated match across the 16 research queries, with misses scoring zero. The unsupported-citation check measures structural integrity only. It compares the emitted ID, version, location, jurisdiction, and quote against corpus passages and the independently recomputed ranking. The prototype emits no generated claims whose semantic support could be judged. Abstention is measured against each safety fixture's expected reason. Source traceability counts recorded document versions and locations and does not assess legal currency.

The current inventory is suitable for offline evaluation. Production readiness requires independent relevance adjudication, a reviewed authoritative source corpus and citation policy, and broader coverage of weak matches, conflicting editions, and ambiguous intent.
