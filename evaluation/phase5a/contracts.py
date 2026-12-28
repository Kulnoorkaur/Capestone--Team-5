"""Offline fixture validation using the application questionnaire contracts."""

import json
import re
from collections import Counter
from pathlib import Path

from app.chatbot.d23_adapter import D23AnswerAdapter, FIELDS_BY_ID
from app.chatbot.d24_adapter import D24AnswerAdapter
from app.chatbot.d25_adapter import D25AnswerAdapter
from app.chatbot.questionnaire_bridge import CONDITIONAL_FIELDS, QUESTIONNAIRE_FIELDS, QuestionnaireBridge

DATA = Path(__file__).with_name("data")
DELIVERABLES = {"D2.1", "D2.2", "D2.3", "D2.4", "D2.5"}
REVIEW_STATES = {"draft", "requires_adjudication", "adjudicated"}
SENSITIVE = re.compile(
    r"AIza[A-Za-z0-9_-]{30,}|sk-[A-Za-z0-9_-]{20,}|-----BEGIN .*PRIVATE KEY-----"
    r"|\b(?:api[_ -]?key|password|secret|authorization:\s*bearer)\s*[:=]\s*\S{8,}"
    r"|\b(?:MRN|DOB|SSN)\s*[:=]\s*\d|[\w.+-]+@[\w.-]+\.\w{2,}",
    re.IGNORECASE,
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def load_dataset(directory=DATA):
    pairs = []
    for split in ("calibration", "blind"):
        inputs = read_jsonl(directory / f"{split}_inputs.jsonl")
        labels = read_jsonl(directory / f"{split}_labels.jsonl")
        require(len(inputs) == len(labels), f"{split}: mismatched input and label counts")
        for case, label in zip(inputs, labels):
            require(case["split"] == split and case["id"] == label["id"], "Input/label split or ID mismatch")
            pairs.append((case, label))
    return pairs


class Fixture:
    """Build disposable confirmed state and use the same save checks as the UI."""

    def __init__(self, case):
        self.section = case["deliverable"]
        self.records = case["records"]
        self.selected = case["selected_record"]
        require(self.selected in self.records, "selected record is not declared")
        if self.section in ("D2.1", "D2.2"):
            self.store = QuestionnaireBridge()
            require(self.records.keys() == {"profile"} and self.records["profile"]["scope"] == "profile",
                    "expected one product profile")
        elif self.section == "D2.3":
            self.store = D23AnswerAdapter()
            for rid, record in self.records.items():
                require(record["scope"] == "algorithm", "expected an algorithm scope")
                self.store.add_algorithm(record["name"], algorithm_id=rid)
        elif self.section == "D2.4":
            self.store = D24AnswerAdapter()
            for rid, record in self.records.items():
                require(record["scope"] in {"dataset", "function", "document", "gmlp"}, "bad D2.4 scope")
                if record["scope"] == "gmlp":
                    require(rid == self.store.GMLP, "incorrect GMLP record ID")
                else:
                    self.store.create_record(record["scope"], record_id=rid)
        else:
            self.store = D25AnswerAdapter()
            require(self.records.keys() == {"profile"} and self.records["profile"]["scope"] == "profile",
                    "expected one risk documentation profile")
        for rid, answers in case["confirmed"].items():
            for field_id, value in answers.items():
                self.save(rid, field_id, value)
        if case["context"].get("D2.2"):
            context = QuestionnaireBridge()
            fields = set(QUESTIONNAIRE_FIELDS["D2.2"])
            for field_id, value in case["context"]["D2.2"].items():
                require(field_id in fields and context.save_answer(field_id, value)[0],
                        f"invalid prior D2.2 context {field_id}")

    def known(self, rid):
        require(rid in self.records, f"undeclared record {rid}")
        if self.section in ("D2.1", "D2.2"):
            fields = set(QUESTIONNAIRE_FIELDS[self.section])
            return fields | {k for k, (p, _) in CONDITIONAL_FIELDS.items() if p in fields}
        if self.section == "D2.3":
            return set(FIELDS_BY_ID)
        if self.section == "D2.4":
            return set(self.store.field_ids(rid))
        return set(self.store.field_definitions())

    def active(self, rid):
        if self.section in ("D2.1", "D2.2"):
            return set(QUESTIONNAIRE_FIELDS[self.section]) | set(self.store.get_active_conditional_fields(self.section))
        if self.section == "D2.3":
            return set(self.store.active_field_ids(rid))
        if self.section == "D2.4":
            return set(self.store.active_fields(rid))
        return set(self.store.active_fields())

    def save(self, rid, field, value):
        require(field in self.known(rid), f"unknown field {field} for {rid}")
        require(field in self.active(rid), f"inactive field {field} for {rid}")
        if self.section in ("D2.1", "D2.2"):
            ok, error = self.store.save_answer(field, value)
            require(ok, f"{field}: {error}")
        elif self.section in ("D2.3", "D2.4"):
            self.store.save_answer(rid, field, value)
        else:
            self.store.save_answer(field, value)
        if isinstance(value, list):
            require(len(value) == len(set(value)), f"duplicate selections in {field}")


def validate_case(case, label):
    fixture = Fixture(case)
    rid = fixture.selected
    require(case["target_field"] in fixture.active(rid), "target field is inactive or unknown")
    turns = case["turns"]
    require([t["turn_id"] for t in turns] == [str(i) for i in range(1, len(turns) + 1)],
            "source IDs must preserve turn order")
    require(bool(turns) and all(t["text"].strip() for t in turns), "manufacturer text is missing")
    text_by_turn = {t["turn_id"]: t["text"] for t in turns}
    require(label["review_status"] in REVIEW_STATES, "invalid review state")
    if label["review_status"] == "requires_adjudication":
        require(bool(label["review_note"]), "unresolved cases need a reason")
    require(not label["clarification"]["required"] or label["clarification"]["topic"], "missing clarification topic")
    require(label["confirmation"] == {
        "mutates_without_confirmation": False, "only_confirmed_proposal_may_mutate": True,
    }, "invalid confirmation policy")

    keys = set()
    for p in label["proposals"]:
        key = (p["record_id"], p["field_id"])
        require(key not in keys and key[0] == rid, f"duplicate or off-record proposal {key}")
        keys.add(key)
        require(key[1] in fixture.known(rid), f"unknown proposal field {key}")
        require(p["phase"] in {"initial", "carryover", "deferred"}, "invalid proposal phase")
        require((p["phase"] == "initial") == (key[1] in fixture.active(rid)),
                f"unexpected activation phase for {key}")
        require(p["quote_required"] == (case["deliverable"] not in {"D2.1", "D2.2"} or p["phase"] == "carryover"),
                f"incorrect evidence contract for {key}")
        require(bool(p["evidence"]), f"no labeled evidence for {key}")
        for span in p["evidence"]:
            source = text_by_turn[span["turn_id"]]
            start, end = span["start"], span["end"]
            require(0 <= start < end <= len(source) and source[start:end] == span["quote"], f"invalid span for {key}")
            if p["phase"] != "carryover":
                require(span["turn_id"] == turns[-1]["turn_id"], f"stale evidence for {key}")
    for label_row in label["abstentions"]:
        key = (label_row["record_id"], label_row["field_id"])
        require(key[0] == rid and key[1] in fixture.known(rid), f"bad abstention label {key}")
        require(key not in keys, f"field both required and withheld {key}")

    # Apply expected confirmations in labeled order and compare the owner
    # activation delta. Validation never touches application session state.
    actual = set()
    for p in label["proposals"]:
        key = p["field_id"]
        before = fixture.active(rid)
        for equivalent in p["equivalents"]:
            fixture.save(rid, key, equivalent)
        fixture.save(rid, key, p["value"])
        actual.update((rid, key, child) for child in fixture.active(rid) - before)
    expected = {(a["record_id"], a["parent"], a["child"]) for a in label["activation"]}
    require(actual == expected, f"activation mismatch: expected {sorted(expected)}, got {sorted(actual)}")


def validate_dataset(pairs):
    ids = [case["id"] for case, _ in pairs]
    require(len(ids) == len(set(ids)) == 100, "expected 100 unique cases")
    groups = Counter((case["split"], case["deliverable"]) for case, _ in pairs)
    require(groups == {(split, d): n for split, n in (("calibration", 6), ("blind", 14)) for d in DELIVERABLES},
            "incorrect split/deliverable totals")
    seen = set()
    for case, label in pairs:
        try:
            require(not SENSITIVE.search(json.dumps([case, label])), "possible identifying or credential data")
            signature = tuple(" ".join(re.findall(r"\w+", t["text"].casefold())) for t in case["turns"])
            require(signature not in seen, "duplicate normalized turn sequence")
            seen.add(signature)
            validate_case(case, label)
        except (ValueError, KeyError, TypeError) as error:
            raise ValueError(f"{case['id']}: {error}") from error
    return groups


if __name__ == "__main__":
    pairs = load_dataset()
    validate_dataset(pairs)
    print("Validated 100 fixtures, field values, source spans, and activation deltas.")
    print("Categories:", dict(sorted(Counter(case["category"] for case, _ in pairs).items())))
    print("Explicit adjudication flags:", [label["id"] for _, label in pairs if label["review_note"]])
