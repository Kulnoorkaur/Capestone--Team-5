"""Project D1.6 catalog data for D2.6 display and export."""

from reference.catalog.source_catalog import resolve_requirement


def source_metadata_by_framework(result, requirement_rows, catalog):
    """Build presentation metadata without modifying the assessment or catalog."""
    rows_by_framework = {framework: {} for framework in result["frameworks"]}
    for row in requirement_rows:
        if row["framework"] in rows_by_framework:
            rows_by_framework[row["framework"]][row["requirement_id"]] = row["mapping_status"]
    for framework, tree in result["frameworks"].items():
        for node in tree["nodes"]:
            for requirement_id in node["requirement_ids"]:
                rows_by_framework[framework][requirement_id] = "Direct D2.6 tree node"

    return {
        framework: {
            requirement_id: requirement_metadata(catalog, requirement_id, framework, mapping)
            for requirement_id, mapping in sorted(rows.items())
        }
        for framework, rows in rows_by_framework.items()
    }


def requirement_metadata(catalog, requirement_id, framework, mapping):
    result = {"mapping_status": mapping}
    if requirement_id not in catalog["requirements"]:
        return {**result, "availability": "requirement_not_found"}
    requirement = resolve_requirement(catalog, requirement_id)
    metadata = requirement["metadata"]
    if metadata["Framework"] != framework:
        return {**result, "availability": "framework_mismatch", "recorded_framework": metadata["Framework"]}

    review = requirement["review_status"]
    return {
        **result,
        "availability": "recorded",
        "review_status": review,
        "review_label": ("Draft — Pending Peer Review" if review and review.casefold().startswith("draft")
                         else review or "Review Status Not Recorded"),
        "requirement_level_pinpoint": requirement["source_pinpoint"],
        "pinpoint_status": requirement["pinpoint_status"],
        "effective_or_transition_date": metadata["Effective / Transition Date"],
        "effective_date_status": requirement["effective_date_status"],
        "source_link_status": requirement["source_link_status"],
        "sources": [source_metadata(link) for link in requirement["source_links"]],
        "unresolved_questions": [
            {
                "issue_id": link["issue_id"],
                "status": link["status"],
                "recorded_status": link["question"]["metadata"]["Status"] if link["question"] else None,
                "question": link["question"]["metadata"]["Question / Uncertainty"] if link["question"] else None,
            }
            for link in requirement["unresolved_question_links"]
        ],
    }


def source_metadata(link):
    result = {"source_id": link["source_id"], "link_status": link["status"]}
    source = link["source"]
    if source is None:
        return result
    metadata = source["metadata"]
    return {
        **result,
        "framework": metadata["Framework"],
        "title": metadata["Source Title"],
        "authority": metadata["Issuing Authority"],
        "source_type": metadata["Source Type"],
        "source_type_category": source["source_type"],
        "edition": metadata["Date / Version"],
        "edition_status": source["edition_status"],
        "official_url": metadata["Official URL"],
        "url_status": source["url_status"],
        "date_accessed": metadata["Date Accessed"],
        "missing_metadata": list(source["missing_metadata"]),
        "verification_status": source["verification_status"],
    }
