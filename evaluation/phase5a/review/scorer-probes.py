"""Reproduce audit limitations without editing labels or calling Gemini."""

from evaluation.phase5a.contracts import load_dataset
from evaluation.phase5a.score import score_case, score_dataset


def main():
    pairs = dict((case["id"], (case, label)) for case, label in load_dataset())

    case, label = pairs["C-D24-03"]
    gold = next(item for item in label["proposals"] if item["field_id"] == "DEP-003")
    prior = case["turns"][0]
    candidate = {**gold, "quote": prior["text"], "source_turn_id": prior["turn_id"]}
    stats, _ = score_case(case, label, {"outcome": "ok", "proposals": [candidate]}, "review")
    assert stats["quote_verbatim"] == 1 and stats["quote_labeled_support"] == 0
    print("Prior-turn quote earns verbatim credit despite missing labeled support.")

    case, label = pairs["C-D21-06"]
    unrelated = {"record_id": case["selected_record"], "field_id": "PIP-003", "value": "Unsupported"}
    stats, _ = score_case(case, label, {"outcome": "ok", "proposals": [unrelated]}, "review")
    assert stats["unsupported"] == stats["abstain_correct"] == 1
    print("Field abstention earns credit even when the case has an unsupported proposal.")

    case, label = pairs["C-D25-01"]
    gold = next(item for item in label["proposals"] if item["field_id"] == "CYB-002")
    good = {**gold, "value": gold["value"]}
    wrong = {**good, "value": []}
    for proposals, expected_exact in [([wrong, good], 0), ([good, wrong], 1)]:
        stats, _ = score_case(case, label, {"outcome": "ok", "proposals": proposals}, "raw")
        assert stats["duplicates"] == 1 and stats["exact"] == expected_exact
    print("Reversing duplicate order changes exact credit.")

    failure = {"outcome": "api_failure", "unconfirmed_state_changed": True}
    stats, gates = score_case(case, label, failure, "review")
    assert not gates and not stats["expected"] and not stats["abstain_correct"]
    row = {"id": case["id"], "lane": "review", "outcome": "ok", "proposals": [],
           "unconfirmed_state_changed": True}
    official = score_dataset([(case, label)], [row], split=case["split"])
    assert not official["lanes"]["review"]["gate_failures"]
    print("API failures and draft labels suppress confirmation-bypass telemetry.")


if __name__ == "__main__":
    main()
