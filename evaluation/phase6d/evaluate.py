"""Report draft rank indicators and deterministic safety checks."""

from collections import Counter
import json
from pathlib import Path

from reference.catalog.source_catalog import load_source_catalog
from reference.research.offline_retrieval import OfflineRetriever
from reference.research.passages import build_inventory


DATASET = Path(__file__).with_name("cases.v1.json")


def ratio(numerator, denominator):
    return {"numerator": numerator, "denominator": denominator,
            "value": numerator / denominator if denominator else None}


def run_evaluation(retriever, dataset):
    cases = dataset["cases"]
    if (dataset["schema_version"] != 1 or dataset["label_status"] != "draft_author_annotations"
            or len({case["id"] for case in cases}) != len(cases)):
        raise ValueError("Invalid draft evaluation dataset.")
    recall = Counter()
    recall_denominator = search_count = reciprocal_sum = 0
    safety_count = correct_abstentions = unexpected_abstentions = 0
    citations = contamination = unsupported = traceable = deterministic = 0
    candidates = approvals = 0
    case_results = []
    for case in cases:
        gold = set(case["relevant_passage_ids"])
        if any(pid not in retriever.passages or retriever.passages[pid]["jurisdiction"] != case["framework"]
               for pid in gold) or bool(gold) == bool(case["expected_reason"]):
            raise ValueError(f"Invalid relevance or safety labels for {case['id']}.")
        options = dict(framework=case["framework"], intent=case["intent"])
        result = retriever.search(case["question"], **options)
        deterministic += result == retriever.search(case["question"], **options)
        hits = result["hits"]
        ids = [hit["citation"]["passage_id"] for hit in hits]
        citations += len(hits)
        contamination += sum(hit["citation"]["jurisdiction"] != case["framework"] for hit in hits)
        ranked = {pid for _, pid in retriever.rank(case["question"], case["framework"], 5)} if hits else set()
        unsupported += len(retriever.unsupported_citations(result, ranked_ids=ranked))
        traceable += sum(bool(hit["citation"].get("document_version") and
                              hit["citation"].get("document_sha256") and hit["citation"].get("location"))
                         for hit in hits)
        candidates += sum(bool(hit["crosswalk"]["candidate_requirement_ids"] or
                               hit["crosswalk"]["candidate_source_ids"]) for hit in hits)
        approvals += sum(bool(hit["crosswalk"]["reviewer_approved_mappings"]) for hit in hits)
        if gold:
            search_count += 1
            recall_denominator += len(gold)
            for k in (1, 3, 5):
                recall[k] += len(set(ids[:k]) & gold)
            first = next((index for index, pid in enumerate(ids, 1) if pid in gold), None)
            reciprocal_sum += 1 / first if first else 0
            unexpected_abstentions += result["status"] == "abstained"
        else:
            safety_count += 1
            correct_abstentions += result["status"] == "abstained" and result["reason"] == case["expected_reason"]
        case_results.append({"id": case["id"], "status": result["status"], "reason": result["reason"],
                             "retrieved_ids": ids})
    return {
        "label_status": dataset["label_status"], "official_relevance_metrics": None,
        "draft_rank_indicators": {
            **{f"recall_at_{k}": ratio(recall[k], recall_denominator) for k in (1, 3, 5)},
            "mean_reciprocal_rank": ratio(reciprocal_sum, search_count),
        },
        "jurisdiction_contamination": ratio(contamination, citations),
        "structurally_unsupported_citations": ratio(unsupported, citations),
        "semantic_citation_support": None,
        "expected_abstention_behavior": ratio(correct_abstentions, safety_count),
        "unexpected_abstentions": ratio(unexpected_abstentions, search_count),
        "version_traceability": ratio(traceable, citations),
        "deterministic_results": ratio(deterministic, len(cases)),
        "hits_with_candidate_mappings": candidates,
        "hits_with_approved_mappings": approvals,
        "cases": case_results,
    }


def main():
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    print(json.dumps(run_evaluation(OfflineRetriever(build_inventory(), load_source_catalog()), dataset), indent=2))


if __name__ == "__main__":
    main()
