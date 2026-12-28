"""Read-only D1.6 source catalog for offline traceability."""

from datetime import date, time
from pathlib import Path
import re
from urllib.parse import urlsplit

from reference.audit.traceability import (
    APPROVED, WORKBOOK, date_state, placeholder, text, tokens, workbook_rows,
)


REQUIREMENT_ID = re.compile(r"[A-Z]+-[A-Z]+-\d+")
SOURCE_ID = re.compile(r"SRC-[A-Z]+-\d+")
ISSUE_ID = re.compile(r"UQ-[A-Z0-9.]+-\d+")


def workbook_records(rows, id_column, pattern, sheet):
    records = {}
    for row, record in rows:
        identifier = record.get(id_column)
        if not isinstance(identifier, str) or not pattern.fullmatch(identifier.strip()):
            raise ValueError(f"{sheet} row {row} has an invalid {id_column}")
        key = identifier.strip()
        if key in records:
            raise ValueError(f"{sheet} row {row} duplicates {id_column} {key}")
        records[key] = {
            "sheet": sheet,
            "row": row,
            "metadata": {column: value.isoformat() if isinstance(value, (date, time)) else value
                         for column, value in record.items()},
        }
    return dict(sorted(records.items()))


def source_type(value):
    kind = text(value).casefold()
    if kind in {"binding", "binding final rule"}:
        return "binding"
    if kind in {"draft guidance", "draft guidance / consultation source"}:
        return "draft_guidance"
    if kind == "guidance":
        return "guidance"
    if kind == "standard":
        return "standard"
    return "other" if kind and not placeholder(kind) else "unclassified"


def url_state(value):
    value = text(value)
    if not value:
        return "missing"
    try:
        url = urlsplit(value)
        if (url.scheme in {"http", "https"} and url.hostname
                and not any(character.isspace() for character in value)):
            return "recorded_unverified"
    except ValueError:
        pass
    return "unavailable_or_invalid"


def edition_state(value):
    edition = text(value)
    if not edition:
        return "missing"
    if (placeholder(edition)
            or re.search(r"\b(?:current|secondary report|verify|unresolved)\b", edition, re.I)):
        return "unresolved_or_rolling"
    return "recorded_unverified"


def load_source_catalog(workbook_path: Path = WORKBOOK):
    """Build a JSON-compatible catalog from the authoritative workbook.

    Reject malformed or duplicate record IDs. Keep incomplete records and unresolved
    references visible. No value in this catalog attests to legal currency.
    """
    tables, _ = workbook_rows(workbook_path)
    requirements = workbook_records(tables["Master Matrix"], "Requirement ID", REQUIREMENT_ID, "Master Matrix")
    sources = workbook_records(tables["Source Register"], "Source ID", SOURCE_ID, "Source Register")
    questions = workbook_records(tables["Unresolved Questions"], "Issue ID", ISSUE_ID, "Unresolved Questions")

    for source in sources.values():
        metadata = source["metadata"]
        source.update(
            source_type=source_type(metadata["Source Type"]),
            edition_status=edition_state(metadata["Date / Version"]),
            url_status=url_state(metadata["Official URL"]),
            missing_metadata=[column for column in ("Framework", "Source Title", "Issuing Authority",
                                                    "Source Type", "Date / Version", "Official URL", "Date Accessed")
                              if not text(metadata[column]) or placeholder(metadata[column])],
            verification_status="not_verified_by_catalog",
        )

    for requirement in requirements.values():
        metadata = requirement["metadata"]
        review = text(metadata["Review Status"])
        links = []
        for identifier in tokens(metadata["Primary Source ID(s)"]):
            if not SOURCE_ID.fullmatch(identifier):
                status = "invalid_source_id"
            elif identifier not in sources:
                status = "source_not_found"
            elif not text(metadata["Framework"]) or not text(sources[identifier]["metadata"]["Framework"]):
                status = "framework_not_recorded"
            elif sources[identifier]["metadata"]["Framework"] != metadata["Framework"]:
                status = "framework_mismatch"
            else:
                status = "resolved"
            links.append({"source_id": identifier, "status": status})
        pinpoint = metadata["Exact Section / Article / Clause"]
        requirement.update(
            review_status=review or None,
            review_state=("not_recorded" if not review else
                          "reviewed_in_workbook" if review.casefold() in APPROVED else "pending_or_unverified"),
            effective_date_status=date_state(metadata["Effective / Transition Date"], review),
            source_pinpoint=pinpoint,
            pinpoint_status="unresolved" if not text(pinpoint) or placeholder(pinpoint) else "recorded_unverified",
            source_link_status=("missing" if not links else
                                "resolved" if all(link["status"] == "resolved" for link in links) else "needs_review"),
            source_links=links,
            unresolved_question_links=[
                {"issue_id": identifier, "status": "resolved" if identifier in questions else "issue_not_found"}
                for identifier in tokens(metadata["Unresolved Question ID"])
            ],
        )
    return {"requirements": requirements, "sources": sources, "unresolved_questions": questions}


def resolve_requirement(catalog, requirement_id):
    """Return the requirement with its register entries and issue records attached."""
    if not isinstance(requirement_id, str) or not REQUIREMENT_ID.fullmatch(requirement_id):
        raise ValueError("Invalid requirement ID")
    if requirement_id not in catalog["requirements"]:
        raise KeyError(f"Unknown requirement ID: {requirement_id}")
    requirement = catalog["requirements"][requirement_id]
    return {
        **requirement,
        "source_links": [{**link, "source": catalog["sources"].get(link["source_id"])}
                         for link in requirement["source_links"]],
        "unresolved_question_links": [
            {**link, "question": catalog["unresolved_questions"].get(link["issue_id"])}
            for link in requirement["unresolved_question_links"]
        ],
    }
