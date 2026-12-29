"""Deterministic research passage inventory. No production retrieval dependencies."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from docx import Document
from docx.text.paragraph import Paragraph

from reference.audit.traceability import ROOT, TREES, literal_nodes
from reference.catalog.source_catalog import load_source_catalog


MANIFEST = Path(__file__).with_name("manifest.v1.json")
FRAMEWORKS = ("Health Canada", "FDA", "EU MDR", "EU AI Act")
SOURCE_TOKEN = re.compile(r"\bSRC-[\w-]+", re.I)
SOURCE_ID = re.compile(r"SRC-[A-Z]+-\d+")
REQUIREMENT_ID = re.compile(r"(?<![\w-])(?:HC|FDA|MDR|AIA)-[A-Z]+-\d+\b")
URL = re.compile(r'https?://[^\s<>"”]+')
ISSUE_ID = re.compile(r"\bUQ-[A-Z0-9.]+-\d+\b")


def read_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def checked_documents(manifest, root):
    if manifest.get("schema_version") != 1:
        raise ValueError("Unsupported research manifest version.")
    folder = (root / "data/regulatory_documents").resolve()
    seen_ids, seen_hashes = set(), set()
    eligible_frameworks = []
    checked = []
    for record in manifest["documents"]:
        path = (root / record["path"]).resolve()
        if path.parent != folder or path.name != record["original_filename"] or path.suffix != ".docx":
            raise ValueError(f"Invalid canonical path for {record['document_id']}")
        digest = sha256(path.read_bytes()).hexdigest()
        if digest != record["sha256"]:
            raise ValueError(f"Document checksum mismatch: {record['document_id']}")
        if record["document_id"] in seen_ids or digest in seen_hashes:
            raise ValueError("Duplicate document ID or checksum.")
        seen_ids.add(record["document_id"])
        seen_hashes.add(digest)
        if (record["review_status"] != "unverified_team_research"
                or record["authority_type"] != "team_authored_secondary_research"):
            raise ValueError(f"Unexpected authority or review status: {record['document_id']}")
        eligibility = record["retrieval_eligibility"]
        if eligibility == "offline_candidate":
            eligible_frameworks.append(record["jurisdiction"])
            checked.append((record, path))
        elif eligibility != "comparison_only" or record["jurisdiction"] != "Cross-jurisdiction":
            raise ValueError(f"Invalid retrieval eligibility: {record['document_id']}")
    if sorted(eligible_frameworks) != sorted(FRAMEWORKS) or len(seen_ids) != 6:
        raise ValueError("Expected four jurisdictional studies and two comparison documents.")
    return checked


def url_key(value):
    value = value.rstrip(".,;)")
    try:
        parsed = urlsplit(value)
    except ValueError:
        return None
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return None
    return parsed.scheme, parsed.netloc.casefold(), parsed.path.rstrip("/"), parsed.query, parsed.fragment


def source_url_index(catalog):
    index = {}
    for sid, entry in catalog["sources"].items():
        value = entry["metadata"]["Official URL"] or ""
        for url in URL.findall(value):
            key = url_key(url)
            if key is not None:
                index.setdefault(key, set()).add(sid)
    return index


def build_crosswalk(document, section, text, hyperlinks, catalog, nodes, urls):
    framework = document["jurisdiction"]
    sources, requirements = catalog["sources"], catalog["requirements"]
    exact_sources, exact_requirements, unresolved = set(), set(), set()
    url_matches = set()
    for url in {*URL.findall(text), *hyperlinks}:
        url_matches.update(urls.get(url_key(url), ()))
    explicit_sources = set(SOURCE_TOKEN.findall(text))
    for sid in explicit_sources | url_matches:
        if not SOURCE_ID.fullmatch(sid):
            unresolved.add(("invalid_source_id", sid))
        elif sid not in sources:
            unresolved.add(("source_not_found", sid))
        elif sources[sid]["metadata"]["Framework"] != framework:
            unresolved.add(("source_framework_mismatch", sid))
        else:
            exact_sources.add(sid)
    for rid in set(REQUIREMENT_ID.findall(text)):
        if rid not in requirements:
            unresolved.add(("requirement_not_found", rid))
        elif requirements[rid]["metadata"]["Framework"] != framework:
            unresolved.add(("requirement_framework_mismatch", rid))
        else:
            exact_requirements.add(rid)

    candidates = set()
    for rule in document["candidate_topic_rules"]:
        if re.search(rule["pattern"], f"{section}\n{text}", re.I):
            for rid in rule["requirement_ids"]:
                if rid not in requirements or requirements[rid]["metadata"]["Framework"] != framework:
                    unresolved.add(("invalid_candidate_requirement", rid))
                else:
                    candidates.add(rid)
    candidates -= exact_requirements
    linked_requirements = candidates | exact_requirements
    candidate_sources = {link["source_id"] for rid in linked_requirements
                         for link in requirements[rid]["source_links"] if link["status"] == "resolved"}
    for rid in linked_requirements:
        for link in requirements[rid]["source_links"]:
            if link["status"] != "resolved":
                unresolved.add((link["status"], link["source_id"]))
        for issue in requirements[rid]["unresolved_question_links"]:
            if issue["status"] != "resolved":
                unresolved.add((issue["status"], issue["issue_id"]))
    issues = set(ISSUE_ID.findall(text))
    if framework == "FDA" and re.search(r"360e-[34]|\bPCCP\b|predetermined change control plan", text, re.I):
        issues.add("FDA-PCCP-LOCATOR")
    if framework == "EU AI Act" and re.search(r"\b2028\b|transition date|phased application", text, re.I):
        issues.add("UQ-1.4-03")
    return {
        "exact_references": {
            "requirement_ids": sorted(exact_requirements),
            "source_ids": [{"id": sid, "matched_by_url": sid in url_matches,
                            "matched_by_id": sid in explicit_sources} for sid in sorted(exact_sources)],
        },
        "candidate_requirement_ids": sorted(candidates),
        "candidate_source_ids": sorted(candidate_sources - exact_sources),
        "candidate_decision_nodes": [
            {"id": nid, "requirement_ids": sorted(set(rids) & linked_requirements)}
            for fw, nid, rids, _ in nodes if fw == framework and set(rids) & linked_requirements
        ],
        "source_editions": [
            {"source_id": sid, "edition": sources[sid]["metadata"]["Date / Version"],
             "status": sources[sid]["edition_status"]}
            for sid in sorted(candidate_sources | exact_sources)
        ],
        "unresolved_references": [{"kind": kind, "reference": ref} for kind, ref in sorted(unresolved)],
        "unresolved_question_references": sorted(issues),
        "reviewer_approved_mappings": [],
    }


def targets(paragraphs):
    return [link.url for paragraph in paragraphs for link in paragraph.hyperlinks
            if link.url.startswith(("http://", "https://"))]


def document_passages(document, path, catalog, nodes, urls):
    section = document["title"]
    for block, item in enumerate(Document(path).iter_inner_content(), 1):
        if isinstance(item, Paragraph):
            text = item.text.strip()
            if text and (item.style.name.startswith(("Heading", "Title")) or re.match(r"^PART \d+:", text, re.I)):
                section = text
            rows = [("paragraph", None, text, targets([item]))]
        else:
            rows = [("table_row", row, " | ".join(cell.text.strip() for cell in record.cells),
                     targets([p for cell in record.cells for p in cell.paragraphs]))
                    for row, record in enumerate(item.rows, 1)]
        for kind, row, text, links in rows:
            if not text.replace("|", "").strip():
                continue
            suffix = f"b{block}" if row is None else f"b{block}-r{row}"
            yield {
                "passage_id": f"{document['document_id']}:{document['sha256'][:16]}:{suffix}",
                "document_id": document["document_id"], "document_sha256": document["sha256"],
                "document_version": document["document_version"], "jurisdiction": document["jurisdiction"],
                "heading": section, "location": {"kind": kind, "block": block, "row": row},
                "text": text, "review_status": document["review_status"],
                "crosswalk": build_crosswalk(document, section, text, links, catalog, nodes, urls),
            }


def build_inventory(manifest=None, root=ROOT):
    manifest = read_manifest() if manifest is None else manifest
    documents = checked_documents(manifest, root)
    catalog = load_source_catalog()
    nodes = literal_nodes(TREES)
    urls = source_url_index(catalog)
    passages = []
    for document, path in documents:
        extracted = list(document_passages(document, path, catalog, nodes, urls))
        if not extracted:
            raise ValueError(f"No extractable research passages: {document['document_id']}")
        passages.extend(extracted)
    return {"schema_version": 1, "manifest": manifest, "passages": passages}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        inventory = build_inventory()
    except (OSError, ValueError) as error:
        parser.exit(2, f"Unable to build research inventory: {error}\n")
    print(json.dumps(inventory, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
