import json
import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.deliverable_2.questionnaires.risk_documentation import FIELD_LABELS
from app.deliverable_3.risk_validation import validate_risk_documentation


APP = Path(__file__).resolve().parents[1] / "app/deliverable_2/validation/run_risk_documentation.py"
REQUIRED = {
    "RCD-001", "RCD-002", "RCD-007", "CYB-001", "CYB-003", "UID-001",
    "DOC-001", "DOC-002", "DOC-003", "DOC-004",
}
UNCERTAIN = REQUIRED - {"RCD-002", "RCD-007"}
YES_NO_PROGRESS = ("Yes", "No", "In progress", "Unknown")
AUTHORIZED = "Authorized / cleared / approved in at least one jurisdiction"
CATEGORICAL = {
    "RCD-001": YES_NO_PROGRESS,
    "RCD-005": ("Negligible / Minor / Serious / Critical", "Numerical scale", "Other defined scale",
                "Not established", "Unknown"),
    "RCD-006": ("Qualitative categories", "Numerical probability", "Other defined method", "Not assessed", "Unknown"),
    "CYB-001": YES_NO_PROGRESS,
    "CYB-002": ("Medical images", "Patient-identifiable information", "Clinical reports or measurements",
                "User/account information", "Device or system logs", "Other", "Unknown"),
    "CYB-003": ("Yes", "No", "Unknown"),
    "UID-001": YES_NO_PROGRESS,
    "DOC-001": YES_NO_PROGRESS,
    "DOC-002": YES_NO_PROGRESS,
    "DOC-003": YES_NO_PROGRESS,
    "DOC-004": ("Not submitted", "Submission in progress", AUTHORIZED, "Not applicable / not determined", "Unknown"),
}
TRIGGERS = {
    "RCD-005": ("RCD-005-DETAILS", {"Numerical scale", "Other defined scale"}),
    "RCD-006": ("RCD-006-DETAILS", {"Qualitative categories", "Numerical probability", "Other defined method"}),
    "CYB-002": ("CYB-002-OTHER", {"Other"}),
    "DOC-004": ("DOC-004-DETAILS", {AUTHORIZED}),
}


def issues_for(profile, kind):
    return {issue["field_id"] for issue in validate_risk_documentation(profile) if issue["type"] == kind}


class RiskValidationTests(unittest.TestCase):
    def test_missing_and_unknown_policy_for_every_base_field(self):
        self.assertEqual(len(FIELD_LABELS), 25)
        self.assertEqual(issues_for({}, "missing"), REQUIRED)
        for field in FIELD_LABELS:
            for missing in (None, "", "  ", "Select an option", []):
                with self.subTest(field=field, value=missing):
                    self.assertEqual(field in issues_for({field: missing}, "missing"), field in REQUIRED)
            unknown = ["Unknown"] if field == "CYB-002" else "Unknown"
            self.assertNotIn(field, issues_for({field: unknown}, "missing"))
            self.assertEqual(field in issues_for({field: unknown}, "uncertain"), field in UNCERTAIN)

    def test_categorical_options_and_conditional_completeness(self):
        for field, options in CATEGORICAL.items():
            child, triggers = TRIGGERS.get(field, (None, set()))
            for option in ("Select an option", *options) if field != "CYB-002" else options:
                with self.subTest(field=field, option=option):
                    profile = {field: [option] if field == "CYB-002" else option}
                    self.assertEqual(field in issues_for(profile, "missing"),
                                     field in REQUIRED and option == "Select an option")
                    self.assertEqual(issues_for(profile, "conditional"), {child} if option in triggers else set())
                    if child:
                        profile[child] = "Fictional supporting detail"
                        self.assertEqual(issues_for(profile, "conditional"), set())

    def test_other_data_types_with_multiple_values_and_partial_payloads(self):
        child = "CYB-002-OTHER"
        self.assertEqual(issues_for({"CYB-002": ["Medical images", "Other"]}, "conditional"), {child})
        for value in (None, [], "Other"):
            self.assertEqual(issues_for({"CYB-002": value}, "conditional"), set())


class StandaloneRiskWorkflowTests(unittest.TestCase):
    def preview(self, app):
        next(button for button in app.button if button.label.startswith("Preview Risk")).click().run()
        self.assertFalse(app.exception)
        snapshot = app.session_state["risk_profile"]
        self.assertEqual(app.session_state["risk_validation_issues"], validate_risk_documentation(snapshot))
        return snapshot

    def export_payload(self, app):
        # Check the exact payload handed to Streamlit's download widget.
        self.assertEqual(len(app.get("download_button")), 1)
        download = app.get("download_button")[0]
        return download.proto.url

    def test_renderer_options_and_preview_scope(self):
        app = AppTest.from_file(str(APP)).run()
        base = self.preview(app)
        self.assertEqual(set(base), set(FIELD_LABELS))
        selects = iter(app.selectbox)
        for field, options in CATEGORICAL.items():
            actual = app.multiselect[0].options if field == "CYB-002" else next(selects).options
            expected = list(options) if field == "CYB-002" else ["Select an option", *options]
            self.assertEqual(actual, expected, field)
        self.assertTrue(self.export_payload(app))

    def test_all_conditional_widgets_and_export_snapshot(self):
        from unittest.mock import patch

        import streamlit as st

        app = AppTest.from_file(str(APP))
        real_download = st.download_button
        exports = []

        def capture_download(*args, **kwargs):
            exports.append((kwargs["file_name"], kwargs["mime"], json.loads(kwargs["data"])))
            return real_download(*args, **kwargs)

        with patch.object(st, "download_button", side_effect=capture_download):
            app.run()
            app.selectbox[1].select("Numerical scale")
            app.selectbox[2].select("Numerical probability")
            app.selectbox[-1].select(AUTHORIZED)
            app.multiselect[0].set_value(["Medical images", "Other"])
            app.text_area[0].set_value("Fictional RetinaGuard missed referral risk").run()
            first = self.preview(app)
            children = {child for child, _ in TRIGGERS.values()}
            self.assertTrue(children <= first.keys())
            self.assertEqual(issues_for(first, "conditional"), children)

            details = {
                "RCD-005-DETAILS": ("Specify the severity scale", "Fictional severity scale from 1 to 4"),
                "RCD-006-DETAILS": ("Describe the likelihood assessment", "Fictional estimates from replay testing"),
                "CYB-002-OTHER": ("Specify other data", "Synthetic image quality scores"),
                "DOC-004-DETAILS": ("Identify the jurisdiction", "Fictional reference RG-AUTH-01"),
            }
            for label, value in details.values():
                widget = next(w for w in [*app.text_input, *app.text_area] if w.label.startswith(label))
                widget.set_value(value)
            app.run()
            first = self.preview(app)
            for field, (_, value) in details.items():
                self.assertEqual(first[field], value)
            self.assertEqual(issues_for(first, "conditional"), set())

            app.selectbox[1].select("Negligible / Minor / Serious / Critical")
            app.selectbox[2].select("Not assessed")
            app.selectbox[-1].select("Not submitted")
            app.multiselect[0].set_value(["Medical images"]).run()
            self.assertEqual(app.session_state["risk_profile"], first)
            self.assertEqual(exports[-1][2]["profile"], first)

            second = self.preview(app)
            self.assertFalse(children & second.keys())
            self.assertEqual(issues_for(second, "conditional"), set())
            self.assertEqual(second["RCD-002"], "Fictional RetinaGuard missed referral risk")
            self.assertEqual(exports[-1], (
                "risk_documentation_profile.json", "application/json",
                {"profile": second, "validation": {
                    "manual_review_required": True,
                    "issues": validate_risk_documentation(second),
                }},
            ))
