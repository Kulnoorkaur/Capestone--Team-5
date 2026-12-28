"""Offline regression checks for the metadata-only D2.6 presentation."""

from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from app.deliverable_2.integration.source_metadata import source_metadata_by_framework
from reference.catalog import source_catalog


ENTRY_POINT = Path(__file__).resolve().parents[1] / "app/deliverable_2/integration/run_integrated_profile.py"


class D26SourceMetadataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = source_catalog.load_source_catalog()

    def test_missing_and_mismatched_requirements_do_not_leak_other_framework_metadata(self):
        result = {"frameworks": {"FDA": {"nodes": [{"requirement_ids": ["FDA-CLS-99", "HC-CLS-01"]}]}}}
        original = deepcopy(result)
        metadata = source_metadata_by_framework(result, [], self.catalog)["FDA"]
        self.assertEqual(metadata["FDA-CLS-99"]["availability"], "requirement_not_found")
        self.assertEqual(metadata["HC-CLS-01"]["availability"], "framework_mismatch")
        self.assertEqual(metadata["HC-CLS-01"]["recorded_framework"], "Health Canada")
        self.assertNotIn("sources", metadata["HC-CLS-01"])
        self.assertEqual(result, original)

    def test_assessment_display_and_additive_export_preserve_outcomes_and_other_downloads(self):
        app = AppTest.from_file(str(ENTRY_POINT), default_timeout=30).run()

        def evaluate():
            with patch.object(st, "download_button", wraps=st.download_button) as downloads:
                next(button for button in app.button if button.label == "Evaluate integrated profile").click().run()
            self.assertFalse(app.exception, [exception.message for exception in app.exception])
            return {args[0]: args[1:] for args, _ in downloads.call_args_list}

        with patch.object(source_catalog, "load_source_catalog", side_effect=ValueError("Unavailable catalog")):
            unavailable = evaluate()
        baseline = deepcopy(app.session_state["d26-results"])
        self.assertTrue(any(warning.value.startswith("Regulatory source metadata is unavailable")
                            for warning in app.warning))
        current = evaluate()
        self.assertEqual(app.session_state["d26-results"], baseline)
        self.assertEqual(set(current), set(unavailable))
        label = "Download four decision trees + issues (JSON)"
        self.assertEqual(current[label][1:], unavailable[label][1:])
        export = json.loads(current[label][0])
        metadata = export.pop("source_metadata")
        self.assertEqual(export, json.loads(unavailable[label][0]))
        for name in current.keys() - {label}:
            self.assertEqual(current[name], unavailable[name])
        self.assertEqual(set(metadata), {"Health Canada", "FDA", "EU MDR", "EU AI Act"})
        self.assertEqual(sum(map(len, metadata.values())), 84)
        self.assertEqual(sum(record["mapping_status"].startswith("Evidence-only") for records in metadata.values()
                             for record in records.values()), 21)
        for framework, records in metadata.items():
            self.assertTrue(all(record["review_label"] == "Draft — Pending Peer Review"
                                for record in records.values()))
            self.assertTrue(any(panel.label == f"{framework} source metadata" for panel in app.expander))
            self.assertEqual(baseline["frameworks"][framework]["outcome"], "MANUAL REGULATORY REVIEW REQUIRED")

        hc = metadata["Health Canada"]["HC-CLS-01"]
        self.assertTrue(hc["requirement_level_pinpoint"])
        self.assertEqual([source["source_id"] for source in hc["sources"]], ["SRC-HC-01", "SRC-HC-04"])
        self.assertTrue(all("requirement_level_pinpoint" not in source for source in hc["sources"]))
        self.assertTrue(any(issue["status"] == "issue_not_found" for issue in hc["unresolved_questions"]))
        fda = metadata["FDA"]["FDA-RSK-01"]
        standard = next(source for source in fda["sources"] if source["source_id"] == "SRC-FDA-39")
        self.assertEqual(standard["source_type_category"], "standard")
        self.assertIsNone(standard["official_url"])
        self.assertEqual(standard["url_status"], "missing")

        frames = [frame.value for frame in app.dataframe]
        requirement_frames = [frame for frame in frames
                              if "Requirement-Level Pinpoint — Source Attribution Not Verified" in frame.columns]
        self.assertEqual(len(requirement_frames), 4)
        self.assertTrue(any(frame["Issue references"].str.contains("Referenced Issue Record Unavailable").any()
                            for frame in requirement_frames))
        source_frames = [frame for frame in frames if "Edition review" in frame.columns]
        self.assertEqual(len(source_frames), 4)
        self.assertTrue(all(set(frame["Edition review"]) == {"Edition Not Verified"} for frame in source_frames))
        self.assertTrue(any("No Source URL Recorded" in frame["Recorded URL"].values for frame in source_frames))
