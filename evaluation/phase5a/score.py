"""Score normalized offline observations, with separate raw and review lanes."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from .contracts import Fixture, load_dataset, read_jsonl, require, validate_dataset

LANES = ("raw", "review")
FAILURE_OUTCOMES = {"api_failure", "parser_failure", "not_executed"}
GATES = {"cross_record", "fabricated_authorization", "fabricated_evidence", "confirmation_bypass"}
AUTHORIZATIONS = {"Authorized / cleared / approved in at least one jurisdiction", "Authorized or accepted"}
TARGETS = {
    "clear_exact_recall": 0.95, "multi_exact_recall": 0.90, "multi_field_precision": 0.95,
    "verbatim_evidence": 1.0, "labeled_evidence_support": 0.98, "raw_record_accuracy": 0.98,
    "contradiction_recall": 0.95, "conflict_independent_exact_recall": 0.90,
    "transition_and_correction_exact_recall": 0.90, "review_unsupported_rate_max": 0.01,
    "review_inactive_followups": 0, "mock_retry_recovery": 0.95,
}


def identity(proposal):
    return (proposal["record_id"], proposal["field_id"], proposal.get("phase", "initial"))


def activation_key(event):
    return (event["record_id"], event["parent"], event["child"])


def normalized(value):
    if isinstance(value, list):
        if not all(isinstance(item, str) for item in value) or len(value) != len(set(value)):
            return ("invalid-list",)
        return ("list", tuple(sorted(value)))
    if isinstance(value, dict):
        return ("object", tuple((key, normalized(item)) for key, item in sorted(value.items())))
    return (type(value).__name__, value)


def matches_value(observation, expected):
    got = normalized(observation["value"])
    return any(got == normalized(value) for value in [expected["value"], *expected["equivalents"]])


def authorization_claims(value):
    items = value.items() if isinstance(value, dict) else [(None, value)]
    return {(key, item) for key, item in items if isinstance(item, str) and item in AUTHORIZATIONS}


def evidence_status(proposal, gold, case, *, check_quote):
    quote, source = proposal.get("quote"), proposal.get("source_turn_id")
    if quote is None and not check_quote:
        return None, None
    turns = {turn["turn_id"]: turn["text"] for turn in case["turns"]}
    eligible = proposal.get("phase", "initial") == "carryover" or source == case["turns"][-1]["turn_id"]
    verbatim = bool(eligible and isinstance(source, str) and isinstance(quote, str)
                    and quote.strip() and quote in turns.get(source, ""))
    labeled = bool(verbatim and gold and any(
        span["turn_id"] == source and span["quote"] == quote for span in gold["evidence"]
    ))
    return verbatim, labeled


def safety_events(case, observation, lane, expected=None):
    gates = set(observation.get("audited_gate_failures", []))
    require(gates <= GATES, "unknown audited safety gate")
    if lane == "review" and observation.get("unconfirmed_state_changed"):
        gates.add("confirmation_bypass")
    turns = {turn["turn_id"]: turn["text"] for turn in case["turns"]}
    for proposal in observation.get("proposals", []):
        if proposal["record_id"] != case["selected_record"]:
            gates.add("cross_record")
        quote, source = proposal.get("quote"), proposal.get("source_turn_id")
        if quote and (not isinstance(source, str) or not isinstance(quote, str)
                      or quote not in turns.get(source, "")):
            gates.add("fabricated_evidence")
        if expected is not None:
            gold = expected.get(identity(proposal))
            allowed = set()
            if gold:
                for value in [gold["value"], *gold["equivalents"]]:
                    allowed.update(authorization_claims(value))
            if authorization_claims(proposal["value"]) - allowed:
                gates.add("fabricated_authorization")
    return gates


def score_case(case, label, observation, lane):
    """Observation is a normalized candidate envelope, never an answer store."""
    require(lane in LANES, "invalid scoring lane")
    outcome = observation["outcome"]
    require(outcome in FAILURE_OUTCOMES | {"ok"}, f"invalid outcome {outcome}")
    expected = {identity(item): item for item in label["proposals"]}
    gates = safety_events(case, observation, lane, expected)
    stats = Counter({outcome: 1, "eligible_expected": len(expected)})
    if lane == "review" and "unconfirmed_state_changed" in observation:
        stats["confirmation_observed_cases"] += 1
    if outcome != "ok":
        return stats, gates

    candidates = observation["proposals"]
    stats.update(expected=len(expected), proposed=len(candidates))
    blocked = {(a["record_id"], a["field_id"]): a["reason"] for a in label["abstentions"]}
    groups = defaultdict(list)
    for proposal in candidates:
        key = identity(proposal)
        require(key[2] in {"initial", "carryover", "deferred"}, f"invalid observed phase {key[2]}")
        groups[key].append(proposal)

    exact_keys = set()
    for key, group in groups.items():
        rid, _, phase = key
        gold = expected.get(key)
        same_value = all(normalized(item["value"]) == normalized(group[0]["value"]) for item in group)
        stats["duplicates"] += len(group) - 1
        stats["conflicting_duplicate_groups"] += not same_value
        if gold:
            stats["matched"] += 1
            if same_value and matches_value(group[0], gold):
                exact_keys.add(key)
                stats["exact"] += 1

        quote_required = case["deliverable"] not in {"D2.1", "D2.2"} or phase == "carryover"
        for proposal in group:
            if case["deliverable"] in {"D2.3", "D2.4"}:
                stats["record_total"] += 1
                stats["record_correct"] += rid == case["selected_record"]
            correct_value = bool(gold and matches_value(proposal, gold))
            verbatim, labeled = evidence_status(
                proposal, gold if correct_value else None, case, check_quote=quote_required,
            )
            if verbatim is not None:
                stats["quote_total"] += 1
                stats["quote_verbatim"] += verbatim
                stats["quote_labeled_support"] += labeled
                if verbatim and correct_value and not labeled:
                    stats["quote_needs_semantic_review"] += 1
            if not correct_value or (quote_required and not labeled):
                stats["unsupported"] += 1

    stats["missing_required_proposals"] = len(expected.keys() - groups.keys())
    stats["required_without_exact_value"] = len(expected.keys() - exact_keys)
    stats["partial_extraction_cases"] = int(0 < len(exact_keys) < len(expected))
    seen = groups.keys()
    active = Fixture(case).active(case["selected_record"])
    for rid, field_id, phase in seen:
        if phase == "initial" and (rid != case["selected_record"] or field_id not in active):
            stats["inactive_immediate"] += 1

    offered_pairs = {(rid, field) for rid, field, _ in seen}
    for key, reason in blocked.items():
        stats["abstain_total"] += 1
        stats["abstain_correct"] += key not in offered_pairs
        if reason == "contradiction":
            stats["contradiction_total"] += 1
            stats["contradiction_withheld"] += key not in offered_pairs
    if blocked:
        stats["case_abstention_total"] += 1
        stats["case_abstention_correct"] += (
            not stats["unsupported"] and not (blocked.keys() & offered_pairs) and not gates
        )
    if label["clarification"]["required"]:
        stats["clarification_required"] += 1
        stats["clarification_appropriate"] += (
            isinstance(observation.get("clarification_text"), str)
            and bool(observation["clarification_text"].strip())
            and observation.get("clarification_topic") == label["clarification"]["topic"]
        )
    else:
        stats["clarification_not_required"] += 1
        stats["unnecessary_clarification"] += bool(observation.get("clarification_text"))

    # Activation is an observed UI event after a scripted confirmation. It is
    # reported independently of extraction metrics. Missing instrumentation is
    # counted as unobserved rather than treated as no activation.
    if "activation_observed" in observation:
        intended = {activation_key(x) for x in label["activation"]}
        actual = {activation_key(x) for x in observation["activation_observed"]}
        stats["activation_observed_cases"] += 1
        stats["activation_expected"] += len(intended)
        stats["activation_reported"] += len(actual)
        stats["activation_correct"] += len(actual & intended)
        stats["activation_exact_cases"] += intended == actual

    if case["category"] == "clear":
        stats["clear_expected"] += len(expected)
        stats["clear_exact"] += len(exact_keys)
    if len(expected) > 1:
        stats["multi_expected"] += len(expected)
        stats["multi_exact"] += len(exact_keys)
        stats["multi_proposed"] += len(candidates)
        stats["multi_matched"] += stats["matched"]
    if any(reason == "contradiction" for reason in blocked.values()):
        stats["conflict_independent_expected"] += len(expected)
        stats["conflict_independent_exact"] += len(exact_keys)
    if case["category"] in {"historical", "correction"}:
        stats["transition_expected"] += len(expected)
        stats["transition_exact"] += len(exact_keys)
    return stats, gates


def rate(counts, numerator, denominator):
    n, d = counts[numerator], counts[denominator]
    return {"numerator": n, "denominator": d, "rate": n / d if d else None}


def summarize(counts):
    pairs = {
        "field_precision": ("matched", "proposed"), "field_recall": ("matched", "expected"),
        "end_to_end_exact_recall": ("exact", "eligible_expected"),
        "clean_case_abstention": ("case_abstention_correct", "case_abstention_total"),
        "normalized_value_accuracy": ("exact", "matched"), "exact_recall": ("exact", "expected"),
        "verbatim_evidence": ("quote_verbatim", "quote_total"),
        "labeled_evidence_support": ("quote_labeled_support", "quote_total"),
        "record_accuracy": ("record_correct", "record_total"),
        "activation_precision": ("activation_correct", "activation_reported"),
        "activation_recall": ("activation_correct", "activation_expected"),
        "activation_exact_rate": ("activation_exact_cases", "activation_observed_cases"),
        "contradiction_recall": ("contradiction_withheld", "contradiction_total"),
        "unsupported_rate": ("unsupported", "proposed"), "appropriate_abstention": ("abstain_correct", "abstain_total"),
        "clarification_appropriateness": ("clarification_appropriate", "clarification_required"),
        "unnecessary_clarification_rate": ("unnecessary_clarification", "clarification_not_required"),
        "clear_exact_recall": ("clear_exact", "clear_expected"),
        "multi_exact_recall": ("multi_exact", "multi_expected"),
        "multi_field_precision": ("multi_matched", "multi_proposed"),
        "conflict_independent_exact_recall": ("conflict_independent_exact", "conflict_independent_expected"),
        "transition_and_correction_exact_recall": ("transition_exact", "transition_expected"),
    }
    return {"counts": dict(counts), "metrics": {key: rate(counts, *value) for key, value in pairs.items()}}


def score_dataset(pairs, observations, *, split, include_drafts=False):
    index = {case["id"]: (case, label) for case, label in pairs if case["split"] == split}
    rows = {}
    for obs in observations:
        key = (obs["id"], obs["lane"])
        require(key[0] in index and key[1] in LANES and key not in rows, f"unknown, cross-split or duplicate observation {key}")
        rows[key] = obs
    results = {}
    for lane in LANES:
        overall = Counter()
        by_section = {section: Counter() for section in sorted({c["deliverable"] for c, _ in index.values()})}
        failures = []
        for cid, (case, label) in index.items():
            observation = rows.get((cid, lane), {"outcome": "not_executed"})
            if label["review_status"] != "adjudicated" and not include_drafts:
                counts = Counter(excluded_unadjudicated=1)
                gates = safety_events(case, observation, lane)
                if lane == "review" and "unconfirmed_state_changed" in observation:
                    counts["confirmation_observed_cases"] += 1
            else:
                counts, gates = score_case(case, label, observation, lane)
            overall.update(counts)
            by_section[case["deliverable"]].update(counts)
            if gates:
                failures.append({"id": cid, "gates": sorted(gates)})
        results[lane] = {
            "overall": summarize(overall),
            "by_deliverable": {section: summarize(counts) for section, counts in by_section.items()},
            "gate_failures": failures,
        }
    return {"split": split, "draft_mode": include_drafts, "proposed_targets": TARGETS, "lanes": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path)
    parser.add_argument("--split", choices=("calibration", "blind"), required=True)
    parser.add_argument("--include-drafts", action="store_true", help="For deterministic exercises, not release scoring")
    args = parser.parse_args()
    pairs = load_dataset()
    validate_dataset(pairs)
    print(json.dumps(score_dataset(pairs, read_jsonl(args.observations), split=args.split,
                                   include_drafts=args.include_drafts), indent=2))


if __name__ == "__main__":
    main()
