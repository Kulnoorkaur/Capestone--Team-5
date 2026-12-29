"""Offline four-framework foundation checks."""

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from docx import Document

from reference.audit.traceability import ROOT, TREES, literal_nodes
from reference.catalog.source_catalog import load_source_catalog
from reference.research.passages import (
    FRAMEWORKS, build_crosswalk, build_inventory, checked_documents, read_manifest, source_url_index,
)


class PassageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read_manifest()
        cls.inventory = build_inventory()
        cls.catalog = load_source_catalog()

    def test_inventory_layout_and_deterministic_ids(self):
        passages = self.inventory["passages"]
        self.assertEqual(set(FRAMEWORKS), {p["jurisdiction"] for p in passages})
        ids = [p["passage_id"] for p in passages]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(json.dumps(self.inventory), json.dumps(build_inventory()))
        for fw in FRAMEWORKS:
            scoped = [p for p in passages if p["jurisdiction"] == fw]
            self.assertTrue(any(p["location"]["kind"] == "paragraph" for p in scoped))
            self.assertTrue(any(p["location"]["kind"] == "table_row" for p in scoped))

    def test_comparisons_are_reference_only_and_hashes_match(self):
        for row in self.manifest["documents"]:
            self.assertEqual(sha256((ROOT / row["path"]).read_bytes()).hexdigest(), row["sha256"])
        self.assertEqual({row["deliverable_section"] for row in self.manifest["documents"]
                          if row["retrieval_eligibility"] == "comparison_only"}, {"1.4", "1.5"})
        self.assertFalse({"clinical-role", "comparison"} & {p["document_id"] for p in self.inventory["passages"]})

    def test_unlisted_duplicates_and_placeholders_are_excluded(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for row in self.manifest["documents"]:
                path = root / row["path"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes((ROOT / row["path"]).read_bytes())
            folder = root / "data" / "regulatory_documents"
            (folder / "duplicate.docx").write_bytes((folder / "Health Canada Regulatory Process.docx").read_bytes())
            Document().save(folder / "placeholder.docx")
            self.assertEqual(build_inventory(root=root), self.inventory)

    def test_mismatched_checksums_and_manifest_duplicates_fail_closed(self):
        manifest = deepcopy(self.manifest)
        manifest["documents"][0]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            checked_documents(manifest, ROOT)
        manifest = deepcopy(self.manifest)
        manifest["documents"].append(deepcopy(manifest["documents"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            checked_documents(manifest, ROOT)

    def test_reference_and_candidate_status_and_framework_isolation(self):
        matches = candidates = nodes = 0
        for p in self.inventory["passages"]:
            fw = p["jurisdiction"]
            crosswalk = p["crosswalk"]
            self.assertEqual(crosswalk["reviewer_approved_mappings"], [])
            self.assertEqual(p["review_status"], "unverified_team_research")
            for rid in crosswalk["candidate_requirement_ids"] + crosswalk["exact_references"]["requirement_ids"]:
                self.assertEqual(self.catalog["requirements"][rid]["metadata"]["Framework"], fw)
            for sid in crosswalk["candidate_source_ids"] + [s["id"] for s in crosswalk["exact_references"]["source_ids"]]:
                self.assertEqual(self.catalog["sources"][sid]["metadata"]["Framework"], fw)
            matches += bool(crosswalk["exact_references"]["source_ids"])
            candidates += bool(crosswalk["candidate_requirement_ids"])
            nodes += bool(crosswalk["candidate_decision_nodes"])
        self.assertGreater(min(matches, candidates, nodes), 0)

    def test_invalid_missing_and_cross_framework_refs_are_visible(self):
        fda = next(row for row in self.manifest["documents"] if row["document_id"] == "fda")
        result = build_crosswalk(fda, "PCCP", "SRC-FDA-WRONG, SRC-FDA-999, SRC-HC-02; FDA-CHG-02.",
                                 [], self.catalog, literal_nodes(TREES), source_url_index(self.catalog))
        kinds = {issue["kind"] for issue in result["unresolved_references"]}
        self.assertTrue({"invalid_source_id", "source_not_found", "source_framework_mismatch"} <= kinds)
        self.assertEqual(result["exact_references"]["requirement_ids"], ["FDA-CHG-02"])
        self.assertIn("FDA-D26-04", {node["id"] for node in result["candidate_decision_nodes"]})
        self.assertNotIn("FDA-CHG-02", result["candidate_requirement_ids"])

    def test_material_unresolved_questions_remain_visible(self):
        for issue in ("FDA-PCCP-LOCATOR", "UQ-1.4-03"):
            self.assertEqual(self.manifest["unresolved_questions"][issue]["status"], "unresolved")
            self.assertTrue(any(issue in p["crosswalk"]["unresolved_question_references"]
                                for p in self.inventory["passages"]))


if __name__ == "__main__":
    unittest.main()
