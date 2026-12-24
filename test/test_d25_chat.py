import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from app.chatbot import chat_llm
from app.chatbot.d23_adapter import D23AnswerAdapter
from app.chatbot.d24_adapter import D24AnswerAdapter
from app.chatbot.d25_adapter import D25AnswerAdapter
from app.chatbot.d25_metadata import load_d25_fields
from app.deliverable_2.questionnaires.risk_documentation import FIELD_LABELS
from app.deliverable_3.risk_validation import validate_risk_documentation
from test_d25_risk_validation import CATEGORICAL, TRIGGERS


CHAT_APP = Path(__file__).resolve().parents[1] / "app/chatbot/chat_app.py"


class D25AdapterTests(unittest.TestCase):
    def test_owner_fields_options_and_groups(self):
        fields = load_d25_fields()
        base = [field for field in fields if field.parent is None]
        self.assertEqual([field.field_id for field in base], list(FIELD_LABELS))
        self.assertEqual([field.label for field in base], list(FIELD_LABELS.values()))
        self.assertEqual(list(dict.fromkeys(field.group for field in fields)), [
            "01 / Risk Identification", "02 / Risk Controls and Residual Risk",
            "03 / Cybersecurity", "04 / User Information and Documentation",
            "05 / Regulatory Documentation and Evidence",
        ])
        self.assertEqual({field.parent: (field.field_id, set(field.triggers))
                          for field in fields if field.parent}, TRIGGERS)
        self.assertEqual({field.field_id: field.options for field in base if field.options}, CATEGORICAL)
        for field in base:
            options = CATEGORICAL.get(field.field_id)
            for selection in options or ("Fictional RetinaGuard text",):
                with self.subTest(field=field.field_id, value=selection):
                    adapter = D25AnswerAdapter()
                    value = [selection] if field.field_id == "CYB-002" else selection
                    adapter.save_answer(field.field_id, value)
                    self.assertEqual(adapter.get_answers(), {field.field_id: value})
                    self.assertEqual(adapter.validate(), validate_risk_documentation({field.field_id: value}))

    def test_all_followups_activate_take_priority_and_deactivate(self):
        non_triggers = {
            "RCD-005": "Negligible / Minor / Serious / Critical",
            "RCD-006": "Not assessed", "CYB-002": ["Medical images"], "DOC-004": "Not submitted",
        }
        for parent, (child, triggers) in TRIGGERS.items():
            for option in triggers:
                adapter = D25AnswerAdapter()
                with self.subTest(parent=parent, option=option):
                    self.assertNotIn(child, adapter.active_fields())
                    with self.assertRaises(ValueError):
                        adapter.save_answer(child, "Inactive answer")
                    adapter.save_answer(parent, [option] if parent == "CYB-002" else option)
                    self.assertEqual(adapter.next_field(), child)
                    self.assertIn(child, {issue["field_id"] for issue in adapter.validate()})
                    adapter.save_answer(child, "Fictional confirmed supporting detail")
                    adapter.save_answer(parent, non_triggers[parent])
                    self.assertNotIn(child, adapter.get_answers())
                    self.assertNotIn(child, adapter.active_fields())
                    self.assertNotIn(child, {issue["field_id"] for issue in adapter.validate()})

    def test_rejects_invalid_values_and_keeps_missing_distinct_from_unknown(self):
        adapter = D25AnswerAdapter()
        for field, value in (
            ("RCD-999", "Yes"), ("RCD-002", ""), ("RCD-002", ["Text"]),
            ("RCD-001", None), ("RCD-001", "Select an option"), ("RCD-001", "Maybe"),
            ("CYB-002", "Other"), ("CYB-002", []), ("CYB-002", ["Bogus"]),
            ("CYB-002", ["Other", "Other"]),
        ):
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                adapter.save_answer(field, value)
        self.assertEqual(adapter.get_answers(), {})
        adapter.save_answer("RCD-001", "Unknown")
        selections = ["Medical images", "Unknown", "Other"]
        adapter.save_answer("CYB-002", selections)
        selections.clear()
        self.assertEqual(adapter.get_answers()["CYB-002"], ["Medical images", "Unknown", "Other"])
        self.assertIn(("RCD-001", "uncertain"), {(i["field_id"], i["type"]) for i in adapter.validate()})
        self.assertNotIn(("RCD-001", "missing"), {(i["field_id"], i["type"]) for i in adapter.validate()})


class D25ChatTests(unittest.TestCase):
    def setUp(self):
        gemini = self.enterContext(patch.object(
            chat_llm, "get_gemini_client", side_effect=AssertionError("Unexpected Gemini request")
        ))
        self.addCleanup(gemini.assert_not_called)
        self.app = AppTest.from_file(str(CHAT_APP), default_timeout=30).run()
        self.state = self.app.session_state

    def click(self, label):
        next(button for button in self.app.button if button.label == label).click().run()
        self.assertFalse(self.app.exception)

    def enter_d25(self):
        self.state.d23_mode = True
        self.state.d24_mode = True
        self.app.run()
        self.click("Continue with gaps")
        self.click("Confirm continue with gaps")

    def choose(self, field):
        next(widget for widget in self.app.selectbox if widget.label == "Risk Documentation question").set_value(field).run()
        self.assertFalse(self.app.exception)

    def test_manual_confirmation_edit_and_return_preserve_all_sections(self):
        bridge = self.state.questionnaire_bridge
        self.assertTrue(bridge.save_answer("PIP-001", "Fictional RetinaGuard AI")[0])
        self.assertTrue(bridge.save_answer("AIF-019", "No")[0])
        algorithms = D23AnswerAdapter()
        algorithm = algorithms.add_algorithm("Fictional detector", "1.0")
        algorithms.save_answer(algorithm, "ACC-001", "Fictional detector 1.0")
        self.state.d23_adapter = algorithms
        datasets = D24AnswerAdapter()
        dataset = datasets.create_record("dataset")
        datasets.save_answer(dataset, "DEP-001.dataset_name_version", "Fictional RetinaGuard cohort")
        self.state.d24_adapter = datasets
        self.enter_d25()
        adapter = self.state.d25_adapter
        self.assertTrue(self.state.d25_mode)
        self.click("Confirm Risk Documentation answer")
        self.assertEqual(adapter.get_answers(), {})
        self.assertTrue(any("Select an allowed answer" in error.value for error in self.app.error))

        next(w for w in self.app.selectbox if w.label == "Draft answer").select("Unknown").run()
        self.assertEqual(adapter.get_answers(), {})
        self.click("Confirm Risk Documentation answer")
        self.assertEqual(adapter.get_answers(), {"RCD-001": "Unknown"})
        self.assertTrue(any("1/25 recorded" in row.value for row in self.app.sidebar.markdown))

        self.choose("RCD-001")
        next(w for w in self.app.selectbox if w.label == "Draft answer").select("Yes").run()
        self.assertEqual(adapter.get_answers()["RCD-001"], "Unknown")
        self.click("Confirm Risk Documentation answer")
        self.click("Back to D2.4")
        self.assertTrue(self.state.d24_mode)
        self.assertEqual(bridge.answers, {"PIP-001": "Fictional RetinaGuard AI", "AIF-019": "No"})
        self.assertEqual(algorithms.get_algorithm(algorithm)["answers"]["ACC-001"]["value"], "Fictional detector 1.0")
        self.assertEqual(datasets.get_answers(dataset)["DEP-001.dataset_name_version"], "Fictional RetinaGuard cohort")
        self.enter_d25()
        self.assertEqual(adapter.get_answers(), {"RCD-001": "Yes"})

    def test_manual_multiselect_conditions_and_confirmation(self):
        self.enter_d25()
        self.choose("CYB-002")
        next(w for w in self.app.multiselect if w.label == "Draft answer").set_value(["Medical images", "Other"]).run()
        self.click("Confirm Risk Documentation answer")
        self.assertEqual(next(w.value for w in self.app.selectbox if w.label == "Risk Documentation question"),
                         "CYB-002-OTHER")
        next(w for w in self.app.text_area if w.label == "Draft answer").set_value("Fictional image-quality scores").run()
        self.click("Confirm Risk Documentation answer")
        self.assertIn("CYB-002-OTHER", self.state.d25_adapter.get_answers())
        self.choose("CYB-002")
        next(w for w in self.app.multiselect if w.label == "Draft answer").set_value(["Medical images"]).run()
        self.assertIn("CYB-002-OTHER", self.state.d25_adapter.get_answers())
        self.click("Confirm Risk Documentation answer")
        self.assertEqual(self.state.d25_adapter.get_answers(), {"CYB-002": ["Medical images"]})
