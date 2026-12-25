"""Version 3 profile round trips and explicit Streamlit restoration."""

import json
import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from app.chatbot import chat_llm
from app.chatbot.d25_adapter import D25AnswerAdapter
from app.chatbot.profile_io import (
    ProfileImportError,
    dump_combined_profile,
    load_combined_profile,
    load_profile_upload,
)
from test_chatbot_combined_d24 import CHAT_APP, sample_backup
from test_d25_risk_validation import TRIGGERS


def make_backup():
    bridge, algorithms, datasets = sample_backup()
    risk = D25AnswerAdapter()
    return bridge, algorithms, datasets, risk


def export(stores):
    bridge, algorithms, datasets, risk = stores
    return dump_combined_profile(bridge, algorithms, dataset_evidence=datasets, risk_documentation=risk)


class D25BackupTests(unittest.TestCase):
    def test_algorithm_references_use_owner_ids_across_combined_versions(self):
        bridge, algorithms, datasets, risk = make_backup()
        bridge.save_answer("AIF-004", "Retinal input processing")
        bridge.save_answer("AIF-006", ["Label"])
        first, second = algorithms.algorithm_ids
        algorithms.save_answer(first, "ACC-002", "AIF-004, AIF-006")
        algorithms.save_answer(second, "ACC-002", "AIF-004")
        for kwargs in ({}, {"dataset_evidence": datasets},
                       {"dataset_evidence": datasets, "risk_documentation": risk}):
            raw = dump_combined_profile(bridge, algorithms, **kwargs)
            payload = json.loads(raw)
            with self.subTest(version=payload["version"]):
                loaded = load_profile_upload(raw.encode())
                self.assertEqual(loaded.algorithms.get_algorithm(second)["answers"]["ACC-002"]["value"], "AIF-004")
                # A known questionnaire ID can be referenced before it is answered.
                del payload["ai_function"]["AIF-004"]
                self.assertEqual(load_profile_upload(json.dumps(payload).encode()).algorithms.algorithm_ids, (first, second))
                answers = payload["algorithms"][1]["answers"]
                target = answers["ACC-002"]
                for value in ("AIF-019-DETAILS", "AIF-004 and AIF-006", "AIF-004; AIF-006"):
                    target["value"] = value
                    loaded = load_profile_upload(json.dumps(payload).encode())
                    self.assertEqual(loaded.algorithms.get_algorithm(second)["answers"]["ACC-002"]["value"], value)
                for value, message in (
                    ("AIF-999", "unresolved.*AIF-999"),
                    ("AIF-004, AIF-999", "unresolved.*AIF-999"),
                    ("AIF-XYZ", "malformed.*AIF-XYZ"),
                    ("AIF-004, AIF-XYZ", "malformed.*AIF-XYZ"),
                    ("AIF-004, invalid", "malformed.*invalid"),
                    ("", "Expected non-empty text"),
                ):
                    with self.subTest(value=value), self.assertRaisesRegex(ProfileImportError, f"ACC-002.*{message}"):
                        target["value"] = value
                        load_profile_upload(json.dumps(payload).encode())
                del answers["ACC-002"]
                self.assertNotIn("ACC-002", load_profile_upload(json.dumps(payload).encode())
                                 .algorithms.get_algorithm(second)["answers"])

    def test_complete_partial_and_empty_round_trip(self):
        stores = make_backup()
        risk = stores[-1]
        for size in ("empty", "partial", "complete"):
            with self.subTest(size=size):
                if size == "partial":
                    risk.save_answer("CYB-002", ["Medical images", "Other"])
                    risk.save_answer("CYB-002-OTHER", "Device calibration metadata")
                if size == "complete":
                    for field_id, field in risk.field_definitions().items():
                        if field.parent:
                            value = "Fictional evidence register §4"
                        elif field_id == "CYB-002":
                            value = risk.get_answers()[field_id]
                        elif field_id in TRIGGERS:
                            value = sorted(TRIGGERS[field_id][1])[0]
                        elif field.options:
                            value = field.options[0]
                        else:
                            value = "Fictional risk management file §2"
                        risk.save_answer(field_id, value)
                    self.assertEqual(len(risk.get_answers()), 29)
                raw = export(stores)
                payload = json.loads(raw)
                self.assertEqual(payload["version"], 3)
                self.assertEqual(payload["risk_documentation"], risk.get_answers())
                restored = load_profile_upload(raw.encode())
                self.assertEqual(restored.risk_documentation.validate(), risk.validate())
                self.assertEqual(json.loads(export((
                    restored.bridge, restored.algorithms, restored.dataset_evidence, restored.risk_documentation,
                ))), payload)

    def test_inactive_followup_is_not_exported(self):
        stores = make_backup()
        risk = stores[-1]
        risk.save_answer("CYB-002", ["Other"])
        risk.save_answer("CYB-002-OTHER", "Calibration metadata")
        risk.save_answer("CYB-002", ["Medical images"])
        self.assertEqual(json.loads(export(stores))["risk_documentation"], {"CYB-002": ["Medical images"]})

    def test_invalid_answers_and_versions(self):
        payload = json.loads(export(make_backup()))
        cases = (
            ([], "risk_documentation"),
            ({"CYB-999": "Unknown"}, "CYB-999"),
            ({"RCD-002": ["Text"]}, "RCD-002"),
            ({"CYB-001": ["Yes"]}, "CYB-001"),
            ({"CYB-001": "Maybe"}, "CYB-001"),
            ({"CYB-002": "Other"}, "CYB-002"),
            ({"CYB-002": []}, "CYB-002"),
            ({"CYB-002": ["Other", "Other"]}, "CYB-002"),
            ({"CYB-002": ["Bogus"]}, "CYB-002"),
            ({"CYB-002": ["Medical images"], "CYB-002-OTHER": "Inactive"}, "CYB-002-OTHER.*inactive"),
        )
        for section, diagnostic in cases:
            with self.subTest(section=section), self.assertRaisesRegex(ProfileImportError, diagnostic):
                load_profile_upload(json.dumps({**payload, "risk_documentation": section}).encode())
        with self.assertRaisesRegex(ProfileImportError, "Unsupported combined profile version: 4"):
            load_profile_upload(json.dumps({**payload, "version": 4}).encode())
        with self.assertRaisesRegex(ProfileImportError, "Unsupported combined profile version: 3"):
            load_combined_profile(json.dumps(payload), allow_d24=True)
        del payload["risk_documentation"]
        with self.assertRaisesRegex(ProfileImportError, "version 3 sections.*risk_documentation"):
            load_profile_upload(json.dumps(payload).encode())


class D25BackupStreamlitTests(unittest.TestCase):
    def setUp(self):
        request = patch.object(chat_llm, "_request_extraction", side_effect=AssertionError("Unexpected Gemini call"))
        self.gemini = request.start()
        self.addCleanup(request.stop)
        self.addCleanup(self.gemini.assert_not_called)
        self.app = AppTest.from_file(str(CHAT_APP), default_timeout=30).run()
        self.state = self.app.session_state
        self.current = D25AnswerAdapter()
        self.current.save_answer("CYB-001", "No")
        self.state.d25_adapter = self.current
        self.state.d25_revision = 9
        self.state.d25_conversation = {"turns": [], "pending": {"CYB-001": {"value": "Yes"}},
                                       "retry": {"message": "Old retry"}, "notice": "Old notice"}
        self.state.ux_review_widget_drafts = {"D2.5": {"d25-review-CYB-001-9": "Yes"}}
        self.state.questionnaire_bridge.save_answer("PIP-001", "Existing fictional product")

    def upload(self, raw):
        self.app.file_uploader(key="profile_upload").set_value(
            ("profile.json", raw.encode(), "application/json"),
        ).run()
        self.assertFalse(self.app.exception)

    def restore(self, label="Restore combined profile"):
        next(button for button in self.app.button if button.label == label).click().run()
        self.assertFalse(self.app.exception)

    def test_invalid_upload_and_valid_preview_leave_current_state_intact(self):
        stores = make_backup()
        stores[-1].save_answer("CYB-001", "In progress")
        raw = export(stores)
        invalid = json.loads(raw)
        invalid["risk_documentation"]["CYB-002-OTHER"] = "Inactive"
        old_bridge = self.state.questionnaire_bridge
        self.upload(json.dumps(invalid))
        self.assertTrue(any("CYB-002-OTHER" in item.value for item in self.app.error))
        self.assertFalse(any(button.label == "Restore combined profile" for button in self.app.button))
        self.upload(raw)
        self.assertIs(self.state.questionnaire_bridge, old_bridge)
        self.assertIs(self.state.d25_adapter, self.current)
        self.assertEqual(self.current.get_answers(), {"CYB-001": "No"})
        self.assertIn("CYB-001", self.state.d25_conversation["pending"])
        self.assertEqual(self.state.d25_revision, 9)

        self.restore()
        self.assertEqual(self.state.d25_adapter.get_answers(), {"CYB-001": "In progress"})
        self.assertEqual(self.state.d25_revision, 10)
        self.assertNotIn("d25_conversation", self.state)
        self.assertNotIn("D2.5", self.state.ux_review_widget_drafts)
        with patch.object(st, "download_button", wraps=st.download_button) as downloads:
            self.app.run()
        exported = next(call.kwargs["data"] for call in downloads.call_args_list
                        if call.args[0] == "Download Profile v3 (D2.1–D2.5)")
        self.assertEqual(json.loads(exported), json.loads(raw))
        self.state.d23_mode = self.state.d24_mode = self.state.d25_mode = True
        self.app.run()
        self.app.selectbox(key="d25-review-question-10").select("CYB-001").run()
        self.assertEqual(self.app.selectbox(key="d25-review-CYB-001-10").value, "In progress")
        self.assertFalse(any(button.label == "Confirm proposal" for button in self.app.button))

    def test_old_profiles_preserve_d25_and_v3_empty_explicitly_replaces_it(self):
        bridge, algorithms, datasets, risk = make_backup()
        for raw, label in (
            ('{"PIP-001":"Legacy fictional product"}', "Restore from JSON"),
            (dump_combined_profile(bridge, algorithms), "Restore combined profile"),
            (dump_combined_profile(bridge, algorithms, dataset_evidence=datasets), "Restore combined profile"),
        ):
            with self.subTest(label=label):
                self.upload(raw)
                self.restore(label)
                self.assertIs(self.state.d25_adapter, self.current)
                self.assertEqual(self.current.get_answers(), {"CYB-001": "No"})
        self.upload(export((bridge, algorithms, datasets, risk)))
        self.assertTrue(any("empty D2.5 section" in item.value for item in self.app.warning))
        self.assertIs(self.state.d25_adapter, self.current)
        self.restore()
        self.assertEqual(self.state.d25_adapter.get_answers(), {})
