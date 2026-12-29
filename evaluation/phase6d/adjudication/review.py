"""Build and validate blind Phase 6D relevance sheets."""

import csv
import json
from pathlib import Path
import random
import re

from evaluation.phase6d.compare import DATASETS
from reference.research.offline_retrieval import citation
from reference.research.passages import build_inventory


HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parent / "review-package.v2.json"
SEED = 6032026
PASSAGE_FIELDS = (
    "question_id", "framework", "question", "passage_id", "passage_text", "document_title",
    "document_location", "document_version", "adjudication_status",
)
PASSAGE_EDITABLE = ("relevance", "confidence", "notes", "group_id", "group_mode")
QUESTION_FIELDS = ("question_id", "framework", "question", "adjudication_status")
QUESTION_EDITABLE = (
    "coverage", "answerability", "evidence_sufficiency", "qualified_review_required",
    "ambiguous", "action", "abstention_reason", "confidence", "notes",
)
CONFIDENCE = {"low", "medium", "high"}
REASONS = {
    "select_one_framework", "invalid_source_reference", "source_framework_mismatch",
    "conflicting_citation", "unresolved_transition_date", "edition_not_verified",
    "qualified_review_required", "insufficient_research_match",
}


class ReviewError(ValueError):
    """A distribution or judgment check failed."""


def text_cell(text):
    # Quoting alone does not prevent spreadsheet formula interpretation.
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) else text


def make_package(package=None, corpus=None):
    if package is None:
        package = json.loads(PACKAGE.read_text(encoding="utf-8"))
    if corpus is None:
        corpus = build_inventory()
    passages = {p["passage_id"]: p for p in corpus["passages"]}
    titles = {d["document_id"]: d["title"] for d in corpus["manifest"]["documents"]}
    rng = random.Random(SEED)
    cases = sorted(package["cases"], key=lambda row: row["id"])
    if len({c["id"] for c in cases}) != len(cases):
        raise ReviewError("Duplicate question ID in source package.")
    expected = {
        row["id"]: (row["framework"], row["question"], split)
        for split, path in DATASETS.items()
        for row in json.loads(path.read_text(encoding="utf-8"))["cases"]
    }
    if {c["id"]: (c["framework"], c["question"], c["split"]) for c in cases} != expected:
        raise ReviewError("Source package does not cover the frozen evaluation questions.")
    rng.shuffle(cases)
    judgment_rows, question_rows, mapping = [], [], {}
    for ordinal, case in enumerate(cases, 1):
        alias = f"Q{ordinal:03d}"
        framework = case["framework"]
        displayed = " / ".join(framework) if isinstance(framework, list) else framework or "Unspecified"
        common = {"question_id": alias, "framework": displayed, "question": text_cell(case["question"]),
                  "adjudication_status": "pending_independent_review"}
        question_rows.append({**common, **dict.fromkeys(QUESTION_EDITABLE, "")})
        pool = {item["passage_id"]: item["proposed_label"] for item in case["passage_pool"]}
        source_ids = set(case["relevant_passage_ids"]) | set(case["baseline"]["retrieved_ids"]) | set(case["candidate"]["retrieved_ids"])
        if len(pool) != len(case["passage_pool"]) or source_ids != pool.keys():
            raise ReviewError(f"Inconsistent or duplicate pool for {case['id']}.")
        order = sorted(pool)
        rng.shuffle(order)
        for pid in order:
            p = passages.get(pid)
            if p is None or p["jurisdiction"] != framework:
                raise ReviewError(f"Invalid or wrong-framework passage {pid}.")
            if package["passages"].get(pid) != {**citation(p), "heading": p["heading"]}:
                raise ReviewError(f"Passage provenance does not match corpus for {pid}.")
            judgment_rows.append({
                **common, "passage_id": pid, "passage_text": text_cell(p["text"]),
                "document_title": text_cell(titles[p["document_id"]]),
                "document_location": json.dumps(p["location"], sort_keys=True),
                "document_version": json.dumps(p["document_version"], sort_keys=True),
                **dict.fromkeys(PASSAGE_EDITABLE, ""),
            })
        mapping[alias] = {
            "original_id": case["id"], "framework": framework, "split": case["split"],
            "draft_labels": pool, "draft_abstention_reason": case["expected_reason"],
            "baseline": case["baseline"], "candidate": case["candidate"],
        }
    return judgment_rows, question_rows, {"schema_version": 1, "seed": SEED, "cases": mapping}


def write_csv(path, rows, headers):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, headers, lineterminator="\n", quoting=csv.QUOTE_ALL)
        writer.writeheader()
        writer.writerows(rows)


def write_package(directory):
    judgments, questions, internal = make_package()
    blind = directory / "blind"
    audit = directory / "internal"
    blind.mkdir(parents=True, exist_ok=True)
    audit.mkdir(parents=True, exist_ok=True)
    write_csv(blind / "passages.csv", judgments, PASSAGE_FIELDS + PASSAGE_EDITABLE)
    write_csv(blind / "questions.csv", questions, QUESTION_FIELDS + QUESTION_EDITABLE)
    with (audit / "ranking-map.json").open("x", encoding="utf-8") as stream:
        json.dump(internal, stream, ensure_ascii=False, indent=2)
        stream.write("\n")


def read_csv(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(fields):
            raise ReviewError(f"Unexpected columns in {path.name}; use the blind template.")
        rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ReviewError(f"Malformed CSV rows in {path.name}.")
    return rows


def validate_rows(actual, expected, immutable, editable, key_fields, *, blank):
    def key(row):
        return tuple(row[field] for field in key_fields)

    reference = {key(row): row for row in expected}
    observed = {}
    for row in actual:
        if set(row) != set(immutable + editable):
            raise ReviewError("Unexpected columns in blind sheet.")
        identity = key(row)
        if identity in observed:
            raise ReviewError(f"Duplicate row {identity}.")
        if identity not in reference:
            raise ReviewError(f"Unknown question or passage {identity}.")
        if any(row[field] != reference[identity][field] for field in immutable):
            raise ReviewError(f"Changed or leaked template content at {identity}.")
        if blank and any(row[field] for field in editable):
            raise ReviewError(f"Reviewer fields must be blank at {identity}.")
        observed[identity] = row
    missing = reference.keys() - observed.keys()
    if missing:
        raise ReviewError(f"Missing review rows: {', '.join('/'.join(item) for item in sorted(missing))}")
    return observed


def load_review(directory, templates, *, blank=False):
    judgments, questions, _ = templates
    p = read_csv(directory / "passages.csv", PASSAGE_FIELDS + PASSAGE_EDITABLE)
    q = read_csv(directory / "questions.csv", QUESTION_FIELDS + QUESTION_EDITABLE)
    passage_rows = validate_rows(p, judgments, PASSAGE_FIELDS, PASSAGE_EDITABLE, ("question_id", "passage_id"), blank=blank)
    question_rows = validate_rows(q, questions, QUESTION_FIELDS, QUESTION_EDITABLE, ("question_id",), blank=blank)
    if blank:
        return None
    groups = resolve_groups(passage_rows)
    for (qid,), row in question_rows.items():
        if row["coverage"] not in {"direct_relevance", "no_direct_relevance"} or row["action"] not in {"retrieve", "abstain"}:
            raise ReviewError(f"Incomplete or unresolved coverage/action for {qid}.")
        if row["confidence"] not in CONFIDENCE:
            raise ReviewError(f"Invalid question confidence for {qid}.")
        for field in ("answerability", "evidence_sufficiency", "qualified_review_required", "ambiguous"):
            if row[field] not in {"yes", "no"}:
                raise ReviewError(f"Incomplete or unresolved {field} for {qid}.")
        if row["action"] == "retrieve" and (
            row["answerability"] != "yes" or row["evidence_sufficiency"] != "yes"
            or row["qualified_review_required"] != "no" or row["ambiguous"] != "no"
        ):
            raise ReviewError(f"Question decisions conflict with retrieval for {qid}.")
        if (row["coverage"] == "direct_relevance") != bool(groups.get(qid)):
            raise ReviewError(f"Coverage does not match direct judgments for {qid}.")
        if row["action"] == "retrieve" and (not groups.get(qid) or row["abstention_reason"]):
            raise ReviewError(f"Retrieval requires a directly relevant unit and no abstention reason for {qid}.")
        if row["action"] == "abstain" and (row["abstention_reason"] not in REASONS or not row["notes"].strip()):
            raise ReviewError(f"Abstention requires a supported reason and reviewer notes for {qid}.")
    return passage_rows, question_rows, groups


def resolve_groups(rows):
    """Count single hits, duplicates as any-of, and adjacent support as all-of."""
    units = {}
    declared = {}
    for (qid, pid), row in rows.items():
        label, group, mode = row["relevance"], row["group_id"], row["group_mode"]
        if label not in {"0", "1", "2"} or row["confidence"] not in CONFIDENCE:
            raise ReviewError(f"Invalid or missing relevance/confidence for {qid}/{pid}.")
        if group or mode:
            if (label != "2" or not re.fullmatch(r"[A-Za-z0-9_-]+", group)
                    or mode not in {"any", "all"} or not row["notes"].strip()):
                raise ReviewError(f"Invalid relevance grouping for {qid}/{pid}.")
            declared.setdefault((qid, group), []).append((pid, mode))
        elif label == "2":
            units.setdefault(qid, []).append(("any", [pid]))
    for (qid, group), members in sorted(declared.items()):
        modes = {mode for _, mode in members}
        pids = sorted(pid for pid, _ in members)
        if len(members) < 2 or len(modes) != 1:
            raise ReviewError(f"Group {qid}/{group} needs multiple members with a common mode.")
        mode = next(iter(modes))
        if mode == "all" and not adjacent(pids):
            raise ReviewError(f"Group {qid}/{group} must use adjacent locations in one document edition.")
        units.setdefault(qid, []).append((mode, pids))
    return units


def adjacent(pids):
    locations = [re.fullmatch(r"(.*):b(\d+)(?:-r(\d+))?", pid) for pid in pids]
    if any(match is None for match in locations) or len({match[1] for match in locations}) != 1:
        return False
    coordinates = sorted((int(match[2]), int(match[3] or 0)) for match in locations)
    return all((b1 == b2 and r2 == r1 + 1) or b2 == b1 + 1
               for (b1, r1), (b2, r2) in zip(coordinates, coordinates[1:]))
