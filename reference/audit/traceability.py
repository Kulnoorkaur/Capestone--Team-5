"""Offline audit of the D1.6 workbook and literal D2.6 mappings."""

import argparse
import ast
from collections import Counter
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[2]
WORKBOOK = ROOT / "reference/Team5_Regulatory_Requirements_Matrix_V1.xlsx"
TREES = ROOT / "app/deliverable_2/integration/run_integrated_profile.py"
ARCHITECTURE = ROOT / "docs/proposed system architecture.md"
BASELINE = dict(requirements=84, sources=70, open_questions=13, direct=63, evidence_only=21)
# Observed V1 crosswalk baseline. Changes require review, not automatic remapping.
EVIDENCE_ONLY = frozenset("""
AIA-CON-02 AIA-REG-01 AIA-RSK-01 FDA-PMS-01 FDA-PMS-02 FDA-QMS-01 FDA-REG-01
HC-CLN-02 HC-CLS-05 HC-DAT-02 HC-LIC-04 HC-PMS-01 HC-PMS-02 HC-PMS-03
HC-PMS-04 HC-PMS-05 HC-PMS-06 HC-PRF-02 MDR-CON-04 MDR-PMS-02 MDR-QMS-01
""".split())
PREFIXES = {"HC": "Health Canada", "FDA": "FDA", "MDR": "EU MDR", "AIA": "EU AI Act"}
COLUMNS = {
    "Master Matrix": (
        "Requirement ID", "Framework", "Primary Source ID(s)", "Exact Section / Article / Clause",
        "Effective / Transition Date", "Decision Rule ID", "Product Profile Field ID",
        "Related Gate(s)", "Review Status", "Unresolved Question ID",
    ),
    "Source Register": (
        "Source ID", "Framework", "Source Title", "Issuing Authority", "Source Type",
        "Date / Version", "Official URL", "Date Accessed",
    ),
    "Unresolved Questions": ("Issue ID", "Framework", "Status", "Question / Uncertainty", "Next Action"),
    "Review Log": ("Framework / Package", "Review Status", "Review Date", "All-Six Review Complete?"),
}
APPROVED = {"reviewed", "approved for v1"}
SEVERITY = {
    "structural": "error", "metadata": "warning", "source_verification": "warning",
    "owner_decision": "warning", "advisory": "info",
}


@dataclass(frozen=True)
class Finding:
    finding_id: str
    severity: str
    category: str
    framework: str | None
    requirement_id: str | None
    source_id: str | None
    decision_node_id: str | None
    gate_id: str | None
    sheet: str | None
    row: int | None
    description: str
    recommended_action: str


def text(value):
    return "" if value is None else str(value).strip()


def placeholder(value):
    return bool(re.match(r"^(?:tbd|tbc|n/s|unknown|not specified|pending)\b", text(value), re.I))


def tokens(value):
    return list(dict.fromkeys(part.strip() for part in re.split("[;,]", text(value)) if part.strip()))


def gate_ids(value):
    for token in tokens(value):
        span = re.fullmatch(r"G(\d{1,2})\s*[-–—]\s*G(\d{1,2})", token)
        if span and 1 <= int(span[1]) <= int(span[2]) <= 10:
            yield from (f"G{num}" for num in range(int(span[1]), int(span[2]) + 1))
        else:
            yield token


def date_state(value, review_status, *, required=None):
    """Requiredness is caller-supplied. The workbook has no dedicated column for it."""
    normalized = text(value).casefold()
    if normalized in {"n/a", "not applicable"} or (not normalized and required is False):
        return "not_applicable"
    if not normalized and required is True:
        return "required_missing"
    if not normalized:
        return "not_yet_reviewed" if text(review_status).casefold() not in APPROVED else "unknown_applicability"
    if placeholder(value) or re.search(r"\b(?:verify|unconfirmed|unresolved)\b", normalized):
        return "verification_needed"
    return "recorded"


def workbook_rows(path):
    workbook = load_workbook(path, read_only=True, data_only=True)
    try:
        tables = {}
        for sheet, expected in COLUMNS.items():
            if sheet not in workbook.sheetnames:
                raise ValueError(f"Missing workbook sheet {sheet!r}")
            rows = iter(workbook[sheet].values)
            header = next(rows, ())
            if not set(expected).issubset(header) or len(set(header)) != len(header):
                raise ValueError(f"Missing or duplicate headers in {sheet!r}")
            tables[sheet] = [(i, dict(zip(header, row))) for i, row in enumerate(rows, 2)
                             if any(value is not None for value in row)]
        if "Overview" not in workbook.sheetnames:
            raise ValueError("Missing workbook sheet 'Overview'")
        overview = list(workbook["Overview"].values)
        header = next((i for i, row in enumerate(overview) if row[:2] == ("Gate", "Primary Purpose")), None)
        if header is None:
            raise ValueError("Missing Overview gate table")
        gates = [(i, text(row[0]), text(row[1])) for i, row in enumerate(overview[header + 1:], header + 2)
                 if row[0] is not None]
        return tables, gates
    finally:
        workbook.close()


def literal_nodes(path):
    """Read the declared node calls as syntax. Never import or execute the app."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    definitions = [stmt.value for stmt in tree.body if isinstance(stmt, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "TREES" for target in stmt.targets)]
    if len(definitions) != 1 or not isinstance(definitions[0], ast.Dict):
        raise ValueError("Expected one literal D2.6 TREES dictionary")
    nodes = []
    for key, group in zip(definitions[0].keys, definitions[0].values):
        framework = ast.literal_eval(key)
        if framework not in PREFIXES.values() or not isinstance(group, ast.List):
            raise ValueError("Unsupported D2.6 framework definition")
        for call in group.elts:
            if (not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name)
                    or call.func.id != "node" or len(call.args) != 6 or call.keywords):
                raise ValueError("Unsupported D2.6 node definition")
            node, _, requirements, _, gates, _ = map(ast.literal_eval, call.args)
            if not isinstance(node, str) or any(
                not isinstance(items, list) or not all(isinstance(item, str) for item in items)
                for items in (requirements, gates)
            ):
                raise ValueError("Invalid D2.6 node identifiers")
            nodes.append((framework, node, requirements, gates))
    return nodes


def architecture_gates(path):
    document = path.read_text(encoding="utf-8")
    section = re.search(r"(?ms)^### 3\.3\b(.*?)(?=^### |\Z)", document)
    if not section:
        raise ValueError("Architecture gate section is missing")
    return [(f"G{number}", label) for number, label in re.findall(r"(?m)^(\d+)\. (.+)$", section[1])]


def audit(tables, gates, nodes, design, *, baseline=BASELINE, evidence_only=EVIDENCE_ONLY,
          date_requirements=None):
    findings = []
    date_counts = Counter()
    date_requirements = date_requirements or {}

    def add(code, category, description, action, *, location=(None, None), framework=None,
            requirement=None, source=None, node=None, gate=None, discriminator=None):
        sheet, row = location
        keys = [framework, requirement, source, node, gate, discriminator]
        suffix = "/".join(str(key) for key in keys if key is not None)
        findings.append(Finding(f"{code}:{suffix or 'workbook'}", SEVERITY[category], category,
                                framework, requirement, source, node, gate, sheet, row,
                                description, action))

    def index(sheet, column, context):
        result = {}
        for row, record in tables[sheet]:
            key = record.get(column)
            if not isinstance(key, str) or not key.strip() or placeholder(key):
                add("invalid-id", "structural", f"Missing or invalid {column}.", "Supply a stable identifier.",
                    location=(sheet, row), discriminator=f"{sheet}/{row}")
                continue
            key = key.strip()
            if key in result:
                identifier = {context: key} if context else {}
                add("duplicate-id", "structural", f"{key} also appears at row {result[key][0]}.",
                    "Resolve duplicate records before using the crosswalk.",
                    location=(sheet, row), discriminator=f"{sheet}/{key}/{row}", **identifier)
            else:
                result[key] = row, record
        return result

    reqs = index("Master Matrix", "Requirement ID", "requirement")
    sources = index("Source Register", "Source ID", "source")
    questions = index("Unresolved Questions", "Issue ID", None)

    for sid, (row, record) in sources.items():
        fw = text(record.get("Framework"))
        ctx = dict(framework=fw, source=sid, location=("Source Register", row))
        prefix = re.fullmatch(r"SRC-([A-Z]+)-\d+", sid)
        if not prefix or PREFIXES.get(prefix[1]) != fw:
            add("source-framework", "structural", "Source ID and framework disagree or use an unsupported format.",
                "Check the source identifier and framework.", **ctx)
        for column in ("Source Title", "Issuing Authority", "Source Type", "Official URL", "Date Accessed"):
            value = text(record.get(column))
            if not value or placeholder(value) or (column == "Official URL" and not re.match(r"https?://[^\s/]+", value)):
                add("source-metadata", "metadata", f"{column} is missing, unresolved, or invalid.",
                    "Verify and record the source metadata.", discriminator=column, **ctx)
        version = text(record.get("Date / Version"))
        if (not version or placeholder(version)
                or re.search(r"\b(?:current|secondary report|verify|unresolved)\b", version, re.I)):
            add("source-version", "source_verification", f"No pinned, verified edition recorded ({version or 'blank'}).",
                "Verify the authoritative edition and record a stable version or as-of date.", **ctx)

    gate_index = {}
    for row, gate, label in gates:
        if gate in gate_index or not re.fullmatch(r"G(?:[1-9]|10)", gate) or not label:
            add("invalid-gate", "structural", f"Invalid or duplicate workbook gate {gate}.",
                "Resolve the workbook gate identifier and name.", gate=gate, location=("Overview", row),
                discriminator=row)
        else:
            gate_index[gate] = row, label
    design_counts = Counter(gate for gate, _ in design)
    for gate, (row, label) in gate_index.items():
        names = [name for key, name in design if key == gate]
        if len(names) != 1:
            add("gate-number", "owner_decision", f"{gate} occurs {len(names)} times in the architecture gate list.",
                "Agree on the canonical gate sequence.", gate=gate, location=("Overview", row))
        elif label.casefold() != names[0].casefold():
            category = "owner_decision" if gate in {"G9", "G10"} else "advisory"
            add("gate-name", category, f"Workbook uses {label!r}; architecture uses {names[0]!r}.",
                "Confirm whether wording is equivalent or a different gate is intended.",
                gate=gate, location=("Overview", row))
    for gate in sorted(design_counts.keys() - gate_index.keys()):
        add("gate-number", "owner_decision", "Architecture gate has no workbook definition.",
            "Agree on the canonical gate sequence.", gate=gate)
    for gate in sorted({f"G{i}" for i in range(1, 11)} - gate_index.keys()):
        add("missing-gate", "structural", "Expected workbook gate is absent.",
            "Check the Overview gate table.", gate=gate, location=("Overview", None))

    node_index = {}
    covered_gates = {}
    by_requirement = {}
    for fw, node, ids, node_gates in nodes:
        if node in node_index:
            add("duplicate-node", "structural", "D2.6 node ID is declared more than once.",
                "Have the D2.6 owner reconcile the duplicate.", framework=fw, node=node)
        node_index[node] = set(ids)
        for gate in set(node_gates) - gate_index.keys():
            add("node-gate", "structural", "D2.6 node uses an undefined gate.",
                "Check the owner-defined gate mapping.", framework=fw, node=node, gate=gate)
        for rid in set(ids):
            if rid not in reqs:
                add("node-requirement", "structural", "D2.6 node references an unknown requirement.",
                    "Check the workbook and D2.6 mapping.", framework=fw, requirement=rid, node=node)
                continue
            row, record = reqs[rid]
            ctx = dict(framework=fw, requirement=rid, node=node, location=("Master Matrix", row))
            by_requirement.setdefault(rid, set()).add(node)
            covered_gates.setdefault(rid, set()).update(node_gates)
            if record.get("Framework") != fw:
                add("node-framework", "structural", f"Requirement belongs to {record.get('Framework')!r}.",
                    "Have the framework owners reconcile the mapping.", **ctx)
            if rid in evidence_only:
                add("evidence-promoted", "structural", "V1 evidence-only requirement appears in a direct D2.6 node.",
                    "Confirm an owner-approved change before treating it as a direct rule.", **ctx)

    for rid, (row, record) in reqs.items():
        fw = text(record.get("Framework"))
        ctx = dict(framework=fw, requirement=rid, location=("Master Matrix", row))
        identifier = re.fullmatch(r"([A-Z]+)-[A-Z]+-\d+", rid)
        if not identifier or PREFIXES.get(identifier[1]) != fw:
            add("requirement-framework", "structural", "Requirement ID and framework disagree.",
                "Check the owner-defined framework and identifier.", **ctx)
        links = tokens(record.get("Primary Source ID(s)"))
        if not links:
            add("missing-source", "metadata", "Requirement has no source IDs.",
                "Add reviewed source references.", **ctx)
        for sid in links:
            if sid not in sources:
                add("unknown-source", "structural", "Requirement source ID is absent from the register.",
                    "Reconcile the reference with the source register.", source=sid, **ctx)
            elif sources[sid][1].get("Framework") != fw:
                add("source-link-framework", "owner_decision", "Requirement cites a source registered to another framework.",
                    "Confirm the intended cross-framework use or correct the link.", source=sid, **ctx)
        pinpoint = record.get("Exact Section / Article / Clause")
        if not text(pinpoint) or placeholder(pinpoint):
            add("missing-pinpoint", "metadata", "Source pinpoint is missing or unresolved.",
                "Record the reviewed article, section, or clause.", **ctx)
        review = record.get("Review Status")
        if text(review).casefold() not in APPROVED:
            add("requirement-review", "source_verification", f"Requirement status is {text(review) or 'blank'}.",
                "Complete the owner and peer review.", **ctx)
        state = date_state(record.get("Effective / Transition Date"), review, required=date_requirements.get(rid))
        date_counts[state] += 1
        if state not in {"recorded", "not_applicable"}:
            category = {"required_missing": "metadata", "verification_needed": "source_verification",
                        "not_yet_reviewed": "advisory", "unknown_applicability": "owner_decision"}[state]
            add("date-" + state.replace("_", "-"), category,
                f"Effective/transition date status is {state.replace('_', ' ')}."
                + (f" Recorded text: {text(record.get('Effective / Transition Date'))}" if state == "verification_needed" else ""),
                "Have the owner verify the authoritative date and document whether it applies.", **ctx)
        for column in ("Product Profile Field ID", "Decision Rule ID"):
            value = record.get(column)
            if not text(value) or placeholder(value):
                add("mapping-placeholder", "metadata", f"{column} is blank or provisional.",
                    "Review the runtime crosswalk before filling the owner workbook.", discriminator=column, **ctx)
        links = record.get("Decision Rule ID")
        if not placeholder(links):
            for node in tokens(links):
                if rid not in node_index.get(node, set()):
                    add("workbook-node", "structural", "Workbook rule reference does not map back to this requirement.",
                        "Reconcile the workbook and D2.6 crosswalk.", node=node, **ctx)
        for gate in sorted(set(gate_ids(record.get("Related Gate(s)")))):
            if gate not in gate_index:
                add("requirement-gate", "structural", "Requirement cites an undefined gate.",
                    "Check the owner-defined gate mapping.", gate=gate, **ctx)
        if rid in covered_gates:
            related = set(gate_ids(record.get("Related Gate(s)"))) & gate_index.keys()
            for gate in sorted(related - covered_gates[rid]):
                add("crosswalk-gate-coverage", "advisory", "Workbook gate is absent from this requirement's direct nodes.",
                    "Confirm whether the gate intentionally remains an evidence-only linkage.", gate=gate, **ctx)
        for issue in tokens(record.get("Unresolved Question ID")):
            if issue not in questions:
                add("unresolved-question-link", "owner_decision", f"{issue} is missing from this workbook's issue log.",
                    "Locate the source package issue or reconcile the workbook link.", discriminator=issue, **ctx)

    open_count = 0
    for issue, (row, record) in questions.items():
        if text(record.get("Status")).casefold() not in {"closed", "resolved"}:
            open_count += 1
            add("open-question", "owner_decision", text(record.get("Question / Uncertainty")),
                text(record.get("Next Action")) or "Assign an owner and resolve the open question.",
                location=("Unresolved Questions", row), framework=text(record.get("Framework")), discriminator=issue)
    for row, record in tables["Review Log"]:
        if (text(record.get("Review Status")).casefold() not in APPROVED
                or not text(record.get("Review Date"))
                or text(record.get("All-Six Review Complete?")).casefold() != "yes"):
            add("package-review", "source_verification", f"Package review is incomplete ({record.get('Review Status')}).",
                "Confirm the documented review date and team sign-off.",
                location=("Review Log", row), framework=text(record.get("Framework / Package")))

    counts = dict(requirements=len(tables["Master Matrix"]), sources=len(tables["Source Register"]),
                  open_questions=open_count, direct=len(by_requirement),
                  evidence_only=len(reqs.keys() - by_requirement.keys()))
    for key, expected in (baseline or {}).items():
        if counts[key] != expected:
            add("baseline", "structural", f"{key} count is {counts[key]}; expected {expected}.",
                "Review the difference before accepting a new baseline.", discriminator=key)
    return {
        "baseline": counts, "expected_baseline": baseline, "effective_date_states": dict(sorted(date_counts.items())),
        "severity_counts": dict(sorted(Counter(item.severity for item in findings).items())),
        "category_counts": dict(sorted(Counter(item.category for item in findings).items())),
        "findings": [asdict(item) for item in sorted(findings, key=lambda item: item.finding_id)],
    }


def summary(report):
    lines = ["# D1.6 offline traceability audit", "",
             "This audit checks repository traceability. Recorded dates and source claims still require review.", "",
             "## Baseline", "", "| Measure | Observed | Expected |", "| --- | ---: | ---: |"]
    for key, count in report["baseline"].items():
        lines.append(f"| {key.replace('_', ' ')} | {count} | {(report['expected_baseline'] or {}).get(key, '—')} |")
    lines.extend(["", "## Findings", ""])
    for category in SEVERITY:
        lines.append(f"- {category.replace('_', ' ').capitalize()} ({SEVERITY[category]}) — "
                     f"{report['category_counts'].get(category, 0)}")
    lines.extend(["", "## Effective and transition dates", ""])
    for state, count in report["effective_date_states"].items():
        lines.append(f"- {state.replace('_', ' ')} — {count}")
    lines.extend(["", "## Selected findings", ""])
    for finding in report["findings"]:
        if (finding["severity"] == "error" or finding["finding_id"].startswith("source-metadata:")
                or (finding["category"] == "owner_decision" and finding["gate_id"])):
            lines.append(f"- {finding['finding_id']} — {finding['description']} {finding['recommended_action']}")
    lines.extend(["", "The JSON report contains every finding and its location."])
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--format", choices=("markdown", "json"), default="markdown")
    args = parser.parse_args()
    try:
        tables, gates = workbook_rows(WORKBOOK)
        report = audit(tables, gates, literal_nodes(TREES), architecture_gates(ARCHITECTURE))
    except (ValueError, OSError, SyntaxError) as error:
        parser.exit(2, f"Unable to audit traceability: {error}\n")
    print(json.dumps(report, indent=2, ensure_ascii=False) if args.format == "json" else summary(report))
    return int(bool(report["severity_counts"].get("error")))


if __name__ == "__main__":
    raise SystemExit(main())
