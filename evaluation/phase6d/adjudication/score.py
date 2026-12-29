"""Offline, gated scoring of independently reviewed passage pools."""

import argparse
from collections import Counter
import json
from pathlib import Path

from evaluation.phase6d.adjudication.review import (
    HERE, ReviewError, load_review, make_package, write_package,
)
from evaluation.phase6d.evaluate import ratio


K_VALUES = (1, 3, 5)
JUDGMENT_FIELDS = {
    "passages": ("relevance", "group_mode", "group_members"),
    "questions": ("coverage", "answerability", "evidence_sufficiency",
                  "qualified_review_required", "ambiguous", "action", "abstention_reason"),
}


def substantive_rows(rows, *, passage):
    """Normalize group names out of disagreement comparisons."""
    if not passage:
        return rows
    groups = {}
    for (qid, pid), row in rows.items():
        if row["group_id"]:
            groups.setdefault((qid, row["group_id"]), set()).add(pid)
    return {key: {**row, "group_members": sorted(groups.get((key[0], row["group_id"]), ()))}
            for key, row in rows.items()}


def disagreements(first, second):
    differences = []
    for index, sheet in enumerate(("passages", "questions")):
        left, right = (substantive_rows(review[index], passage=index == 0) for review in (first, second))
        for key in sorted(left):
            fields = {field: [left[key][field], right[key][field]]
                      for field in JUDGMENT_FIELDS[sheet] if left[key][field] != right[key][field]}
            if fields:
                differences.append({"sheet": sheet, "key": list(key), "differences": fields})
    return differences


def completion_rank(unit, ranking):
    mode, passage_ids = unit
    positions = [ranking.index(pid) + 1 for pid in passage_ids if pid in ranking]
    if not positions or (mode == "all" and len(positions) != len(passage_ids)):
        return None
    return max(positions) if mode == "all" else min(positions)


def aggregate(cases, adjudicated, model):
    _, questions, units = adjudicated
    counts = Counter()
    per_question = []
    for qid, case in cases.items():
        row = questions[(qid,)]
        response = case[model]
        ranking = response["retrieved_ids"][:5]
        if row["action"] == "abstain":
            counts["safety_questions"] += 1
            counts["abstained"] += response["status"] == "abstained"
            counts["correct_abstention_reason"] += (
                response["status"] == "abstained" and response["reason"] == row["abstention_reason"]
            )
            per_question.append({"question_id": qid, "expected_action": "abstain",
                                 "expected_reason": row["abstention_reason"], "actual_status": response["status"],
                                 "actual_reason": response["reason"]})
            continue
        targets = units[qid]
        positions = [rank for unit in targets if (rank := completion_rank(unit, ranking)) is not None]
        counts["ranked_questions"] += 1
        counts["relevance_units"] += len(targets)
        counts["unexpected_abstention"] += response["status"] == "abstained"
        counts["reciprocal_rank_sum"] += 1 / min(positions) if positions else 0
        for k in K_VALUES:
            counts[f"matched_at_{k}"] += sum(rank <= k for rank in positions)
        per_question.append({"question_id": qid, "expected_action": "retrieve",
                             "relevance_units": len(targets), "completion_ranks": positions,
                             "actual_status": response["status"]})
    return {
        "recall": {str(k): ratio(counts[f"matched_at_{k}"], counts["relevance_units"]) for k in K_VALUES},
        "mrr_at_5": ratio(counts["reciprocal_rank_sum"], counts["ranked_questions"]),
        "safety_abstentions": ratio(counts["abstained"], counts["safety_questions"]),
        "correct_abstention_reason": ratio(counts["correct_abstention_reason"], counts["safety_questions"]),
        "unexpected_abstentions": ratio(counts["unexpected_abstention"], counts["ranked_questions"]),
        "per_question": per_question,
    }


def framework_name(framework):
    if isinstance(framework, str):
        return framework
    return "Ambiguous or unspecified"


def score_final(templates, reviewer_a, reviewer_b, final, *, identities):
    """Refuse scores until two complete reviews and an explicit final adjudication exist."""
    if len(identities) != 3 or any(not name.strip() for name in identities) or len(
        {name.strip().casefold() for name in identities}
    ) != 3:
        raise ReviewError("Supply three distinct reviewer/adjudicator identities.")
    if len({path.resolve() for path in (reviewer_a, reviewer_b, final)}) != 3:
        raise ReviewError("Supply separate directories for both reviews and final adjudication.")
    first = load_review(reviewer_a, templates)
    second = load_review(reviewer_b, templates)
    differences = disagreements(first, second)
    adjudicated = load_review(final, templates)
    final_rows = (substantive_rows(adjudicated[0], passage=True), adjudicated[1])
    audit = []
    seen = set()
    for item in differences + disagreements(first, adjudicated):
        sheet, key = item["sheet"], tuple(item["key"])
        if (sheet, key) in seen:
            continue
        seen.add((sheet, key))
        index = 0 if sheet == "passages" else 1
        row = final_rows[index][key]
        if not row["notes"].strip():
            raise ReviewError(f"Final notes must resolve disagreements at: {'/'.join(key)}")
        audit.append({**item, "adjudicator_notes": row["notes"],
                      "adjudicated_values": {field: row[field] for field in JUDGMENT_FIELDS[sheet]}})
    cases = templates[2]["cases"]
    frameworks = sorted({framework_name(case["framework"]) for case in cases.values()})
    return {
        "scope": "adjudicated_review_pool",
        "reviewer_ids": list(identities),
        "disagreements": audit,
        "unresolved_cases": [],
        "models": {name: {
            "overall": aggregate(cases, adjudicated, name),
            "by_framework": {
                framework: aggregate({qid: case for qid, case in cases.items()
                                      if framework_name(case["framework"]) == framework}, adjudicated, name)
                for framework in frameworks
            },
        } for name in ("baseline", "candidate")},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prepare = commands.add_parser("prepare")
    prepare.add_argument("directory", type=Path)
    commands.add_parser("verify")
    for command in ("disagreements", "score"):
        sub = commands.add_parser(command)
        sub.add_argument("reviewer_a", type=Path)
        sub.add_argument("reviewer_b", type=Path)
        if command == "score":
            sub.add_argument("final", type=Path)
            sub.add_argument("--identities", nargs=3, required=True, metavar=("REVIEWER_A", "REVIEWER_B", "ADJUDICATOR"))
    args = parser.parse_args()
    try:
        if args.command == "prepare":
            write_package(args.directory)
            return
        templates = make_package()
        if args.command == "verify":
            load_review(HERE / "blind", templates, blank=True)
            with (HERE / "internal" / "ranking-map.json").open(encoding="utf-8") as stream:
                if json.load(stream) != templates[2]:
                    raise ReviewError("Internal audit mapping differs from the recovered source package.")
            result = {"passage_rows": len(templates[0]), "question_rows": len(templates[1]), "seed": templates[2]["seed"]}
        elif args.command == "disagreements":
            result = disagreements(load_review(args.reviewer_a, templates), load_review(args.reviewer_b, templates))
        else:
            result = score_final(templates, args.reviewer_a, args.reviewer_b, args.final, identities=args.identities)
    except (OSError, ReviewError) as error:
        parser.exit(2, f"Review validation failed: {error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
