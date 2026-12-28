"""Offline tests for the source catalog and its workbook projection."""

from collections import Counter
from datetime import datetime
import json
import unittest
from unittest.mock import patch

from reference.audit.traceability import EVIDENCE_ONLY, WORKBOOK, workbook_rows
from reference.catalog.source_catalog import load_source_catalog, resolve_requirement


class SourceCatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = load_source_catalog()

    def test_valid_requirement_joins_source_with_original_pinpoint(self):
        result = resolve_requirement(self.catalog, "HC-CLS-03")
        link, = result["source_links"]
        self.assertEqual((link["source_id"], link["status"]), ("SRC-HC-02", "resolved"))
        self.assertEqual(link["source"]["metadata"]["Framework"], "Health Canada")
        self.assertEqual(link["source"]["source_type"], "binding")
        self.assertEqual(result["source_pinpoint"], result["metadata"]["Exact Section / Article / Clause"])
        self.assertTrue(result["source_pinpoint"])

    def test_multiple_sources_and_source_types(self):
        result = resolve_requirement(self.catalog, "HC-CLS-01")
        self.assertEqual([link["source_id"] for link in result["source_links"]], ["SRC-HC-01", "SRC-HC-04"])
        source_kinds = {source["source_type"] for source in self.catalog["sources"].values()}
        self.assertTrue({"binding", "guidance", "draft_guidance", "standard"} <= source_kinds)
        self.assertEqual(self.catalog["sources"]["SRC-FDA-39"]["source_type"], "standard")

    def test_missing_and_unavailable_urls(self):
        sources = self.catalog["sources"]
        self.assertEqual(sources["SRC-FDA-39"]["url_status"], "missing")
        self.assertIsNone(sources["SRC-FDA-39"]["metadata"]["Official URL"])
        self.assertIn("Official URL", sources["SRC-FDA-39"]["missing_metadata"])
        self.assertEqual(sources["SRC-MDR-09"]["url_status"], "unavailable_or_invalid")
        self.assertEqual(sources["SRC-MDR-09"]["metadata"]["Official URL"], "not stated (paid standard)")

    def test_editions_and_draft_review_remain_unverified(self):
        result = resolve_requirement(self.catalog, "AIA-DAT-01")
        self.assertEqual(result["review_status"], "Draft – pending peer review")
        self.assertEqual(result["review_state"], "pending_or_unverified")
        self.assertEqual(result["effective_date_status"], "verification_needed")
        sources = self.catalog["sources"].values()
        self.assertEqual(Counter(source["edition_status"] for source in sources),
                         {"recorded_unverified": 21, "unresolved_or_rolling": 49})
        self.assertTrue(all(source["verification_status"] == "not_verified_by_catalog" for source in sources))

    def test_unresolved_questions_keep_missing_links_and_open_status(self):
        result = resolve_requirement(self.catalog, "AIA-DAT-01")
        first, second = result["unresolved_question_links"]
        self.assertEqual((first["issue_id"], first["status"], first["question"]),
                         ("UQ-1.4-02", "issue_not_found", None))
        self.assertEqual(second["issue_id"], "UQ-1.4-03")
        self.assertEqual(second["question"]["metadata"]["Status"], "Open")

    def test_unknown_and_malformed_requirement_ids(self):
        with self.assertRaisesRegex(KeyError, "Unknown requirement ID"):
            resolve_requirement(self.catalog, "HC-CLS-99")
        for invalid in (None, "", "HC-CLS-no", "HC-CLS-01, FDA-APP-01"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, "Invalid requirement ID"):
                resolve_requirement(self.catalog, invalid)

    def test_partial_records_and_invalid_source_links_survive(self):
        tables, gates = workbook_rows(WORKBOOK)
        record = tables["Master Matrix"][0][1]
        record.update({"Primary Source ID(s)": "SRC-FDA-39; SRC-HC-99; broken", "Framework": "Health Canada",
                       "Exact Section / Article / Clause": None, "Effective / Transition Date": None,
                       "Review Status": None, "Review Date": datetime(2025, 1, 1)})
        with patch("reference.catalog.source_catalog.workbook_rows", return_value=(tables, gates)):
            result = resolve_requirement(load_source_catalog(), record["Requirement ID"])
            record["Primary Source ID(s)"] = None
            no_links = resolve_requirement(load_source_catalog(), record["Requirement ID"])
        self.assertEqual([link["status"] for link in result["source_links"]],
                         ["framework_mismatch", "source_not_found", "invalid_source_id"])
        self.assertEqual(result["source_links"][0]["source"]["metadata"]["Framework"], "FDA")
        self.assertEqual(result["source_link_status"], "needs_review")
        self.assertEqual(no_links["source_link_status"], "missing")
        self.assertEqual(result["pinpoint_status"], "unresolved")
        self.assertIsNone(result["source_pinpoint"])
        self.assertEqual(result["review_state"], "not_recorded")
        self.assertEqual(result["metadata"]["Review Date"], "2025-01-01T00:00:00")

    def test_duplicate_and_invalid_workbook_identifiers_fail_clearly(self):
        tables, gates = workbook_rows(WORKBOOK)
        tables["Source Register"].append((75, tables["Source Register"][0][1].copy()))
        with patch("reference.catalog.source_catalog.workbook_rows", return_value=(tables, gates)):
            with self.assertRaisesRegex(ValueError, "Source Register row 75 duplicates Source ID"):
                load_source_catalog()
            tables["Source Register"][-1][1]["Source ID"] = None
            with self.assertRaisesRegex(ValueError, "Source Register row 75 has an invalid Source ID"):
                load_source_catalog()

    def test_preserves_all_workbook_rows_including_evidence_only(self):
        tables, _ = workbook_rows(WORKBOOK)
        counts = {"requirements": ("Master Matrix", "Requirement ID", 84),
                  "sources": ("Source Register", "Source ID", 70),
                  "unresolved_questions": ("Unresolved Questions", "Issue ID", 13)}
        for section, (sheet, key, count) in counts.items():
            records = self.catalog[section]
            self.assertEqual(len(records), count)
            self.assertEqual(set(records), {metadata[key] for _, metadata in tables[sheet]})
            for row, metadata in tables[sheet]:
                observed = records[metadata[key]]
                self.assertEqual((observed["sheet"], observed["row"], observed["metadata"]),
                                 (sheet, row, metadata))
        self.assertEqual(len(EVIDENCE_ONLY), 21)
        for requirement_id in EVIDENCE_ONLY:
            result = resolve_requirement(self.catalog, requirement_id)
            self.assertTrue(all(link["status"] == "resolved" for link in result["source_links"]))

    def test_output_is_stable_and_serializable(self):
        serialized = json.dumps(self.catalog)
        self.assertEqual(serialized, json.dumps(load_source_catalog()))
        self.assertEqual(json.loads(serialized), self.catalog)
        self.assertEqual(sum(len(record["source_links"]) for record in self.catalog["requirements"].values()), 139)
