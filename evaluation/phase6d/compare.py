"""Produce provisional rank comparisons and an unadjudicated review package."""

import argparse
import json
from pathlib import Path

from evaluation.phase6d.evaluate import DATASET, run_evaluation
from reference.catalog.source_catalog import load_source_catalog
from reference.research.offline_retrieval import OfflineRetriever, citation
from reference.research.passages import build_inventory
from reference.research.retrieval_candidate import FieldAwareRetriever


DATASETS = {"baseline": DATASET, "development": Path(__file__).with_name("development.v2.json"),
            "held_out": Path(__file__).with_name("held_out.v2.json")}


def comparison():
    inventory, catalog = build_inventory(), load_source_catalog()
    baseline = OfflineRetriever(inventory, catalog)
    candidate = FieldAwareRetriever(inventory, catalog)
    scores, review, passages = {}, [], {}
    for split, path in DATASETS.items():
        dataset = json.loads(path.read_text(encoding="utf-8"))
        existing, proposed = (run_evaluation(engine, dataset) for engine in (baseline, candidate))
        scores[split] = {"baseline": existing, "candidate": proposed}
        for case, before, after in zip(dataset["cases"], existing["cases"], proposed["cases"], strict=True):
            expected, old, new = (set(row) for row in (case["relevant_passage_ids"], before["retrieved_ids"],
                                                       after["retrieved_ids"]))
            pool = []
            for pid in sorted(expected | old | new):
                passage = baseline.passages[pid]
                passages[pid] = {**citation(passage), "heading": passage["heading"]}
                pool.append({"passage_id": pid, "proposed_label": "draft_relevant" if pid in expected else "unjudged",
                             "reviewer_decision": None, "reviewer_comment": None, "final_label": None})
            review.append({
                **case, "split": split, "adjudication_status": "pending_independent_review",
                "baseline": before, "candidate": after, "passage_pool": pool,
                "disagreement_notes": {
                    "draft_targets_lost_at_5": sorted(expected & (old - new)),
                    "draft_targets_recovered_at_5": sorted(expected & (new - old)),
                    "abstention_reason_differs": before["reason"] != after["reason"],
                },
                "reviewer_decision": None, "reviewer_comment": None, "final_adjudication": None,
            })
    return scores, {"schema_version": 1, "cases": review, "passages": passages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("metrics", "review"), default="metrics")
    args = parser.parse_args()
    metrics, review = comparison()
    print(json.dumps(metrics if args.format == "metrics" else review, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
