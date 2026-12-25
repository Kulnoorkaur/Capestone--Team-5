import json
import unittest
from unittest.mock import patch

import streamlit as st
from streamlit.testing.v1 import AppTest

from app.chatbot import chat_llm
from app.chatbot.d25_adapter import D25AnswerAdapter
from test_d25_chat import CHAT_APP


AUTH = "Authorized / cleared / approved in at least one jurisdiction"


def proposal(value, quote=None):
    return {"value": value, "quote": value if quote is None else quote}


class D25ExtractionTests(unittest.TestCase):
    def extract(self, message, candidates, *, target="RCD-001", source="1", **response_fields):
        adapter = D25AnswerAdapter()
        with patch.object(chat_llm, "_request_extraction", return_value={
            "source_id": source, "candidates": candidates, **response_fields,
        }):
            result = chat_llm.extract_d25_candidates(message, source_id="1", target_field=target, adapter=adapter)
        self.assertEqual(adapter.get_answers(), {})
        return result

    def test_multifield_paraphrases_exact_quotes_and_planned_controls(self):
        completed = "Our risk-management process is established."
        planned = "We plan to add an independent referral check."
        multiselect = "We handle Medical images and Device or system logs."
        harm = "A delayed referral could cause delayed follow-up care."
        candidates, _ = self.extract(f"{completed} {planned} {multiselect} {harm}", {
            "RCD-001": proposal("Yes", completed),
            "RCD-007": proposal(planned),
            "RCD-004": proposal(harm),
            "CYB-002": proposal(["Medical images", "Device or system logs"], multiselect),
            "CYB-005": proposal("All devices encrypt records."),
            "RCD-002": proposal("add an independent referral check"),
        })
        self.assertEqual(set(candidates), {"RCD-001", "RCD-004", "RCD-007", "CYB-002"})
        self.assertEqual(candidates["RCD-007"]["value"], planned)
        self.assertEqual(candidates["CYB-002"]["quote"], multiselect)

    def test_conflicting_cyber_statuses_withhold_only_the_disputed_field(self):
        completed = "Our cybersecurity risk assessment was completed."
        underway = "Our cybersecurity risk assessment is in progress."
        not_started = "Our cybersecurity risk assessment has not yet started."
        not_completed = "We have not completed our cybersecurity risk assessment."
        hazard = "Delayed review may postpone referral."
        for first, second, status in (
            (completed, underway, "Yes"),
            (completed, not_started, "Yes"),
            (completed, not_completed, "Yes"),
            (underway, not_started, "In progress"),
            (not_started, underway, "No"),
        ):
            with self.subTest(first=first, second=second, status=status):
                accepted, notice = self.extract(f"{first} {second} {hazard}", {
                    "CYB-001": proposal(status, first), "RCD-002": proposal(hazard),
                }, target="CYB-001")
                self.assertEqual(set(accepted), {"RCD-002"})
                self.assertEqual(accepted["RCD-002"]["quote"], hazard)
                self.assertIn("conflicting cybersecurity risk assessment statuses", notice)

    def test_cyber_status_transition_correction_and_compatible_negation(self):
        for prior, current, value in (
            ("Our cybersecurity risk assessment was previously in progress.",
             "Our cybersecurity risk assessment is now completed.", "Yes"),
            ("I previously said it was in progress,", "it is completed now.", "Yes"),
            ("Our cybersecurity risk assessment was in progress.",
             "Correction: it is complete now.", "Yes"),
            ("Our cybersecurity risk assessment is not completed.",
             "Our cybersecurity risk assessment is in progress.", "In progress"),
        ):
            with self.subTest(prior=prior, current=current):
                joiner = " but " if prior.endswith(",") else " "
                accepted, notice = self.extract(f"{prior}{joiner}{current}", {
                    "CYB-001": proposal(value, current),
                }, target="CYB-001")
                self.assertEqual(accepted["CYB-001"]["value"], value)
                self.assertEqual(accepted["CYB-001"]["quote"], current)
                self.assertEqual(notice, "")

        completed = "Our cybersecurity risk assessment was completed."
        accepted, _ = self.extract(completed, {
            "CYB-001": proposal("Yes", "Our cybersecurity risk assessment"),
        }, target="CYB-001")
        self.assertEqual(accepted, {})

        current = "now completed."
        accepted, _ = self.extract(
            f"Our cybersecurity assessment was previously in progress, {current}",
            {"CYB-001": proposal("Yes", current)}, target="CYB-001",
        )
        self.assertEqual(accepted["CYB-001"]["quote"], current)

        underway = "our cybersecurity risk assessment is in progress."
        accepted, _ = self.extract(f"{completed.rstrip('.')} and {underway}", {
            "CYB-001": proposal("In progress", underway),
        }, target="CYB-001")
        self.assertEqual(accepted, {})

    def test_unknown_negative_and_ambiguous_statuses(self):
        technical = "Technical documentation is in progress."
        risk = "We might have a risk-management process."
        facts, notice = self.extract(f"{risk} {technical}", {
            "RCD-001": proposal("Yes", risk), "DOC-001": proposal("In progress", technical),
        })
        self.assertEqual(list(facts), ["DOC-001"])
        self.assertTrue(notice)
        for text, candidate, expected in (
            ("Unknown", "Unknown", True),
            ("No", "No", True),
            ("Cybersecurity assessment found no issues.", "No", False),
            ("The cybersecurity assessment will be performed.", "Yes", False),
            ("The cybersecurity assessment is completed. No cybersecurity assessment was performed.", "Yes", False),
        ):
            with self.subTest(text=text):
                quote = text.split(". ")[0].rstrip(".") if candidate == "Yes" else text
                accepted, _ = self.extract(text, {"CYB-001": proposal(candidate, quote)}, target="CYB-001")
                self.assertEqual(bool(accepted), expected)

    def test_regulatory_submission_cannot_prove_authorization(self):
        for text in ("We filed a submission and approval is pending.",
                     "The product is not approved.", "The product will be approved.",
                     "We received a request for authorization.", "The plan was accepted. It was approved.",
                     "We received regulatory approval to conduct a study.",
                     "Reference RG-AUTH-001 contains the submission receipt."):
            with self.subTest(text=text):
                proposals, _ = self.extract(text, {"DOC-004": proposal(AUTH, text)}, target="DOC-004")
                self.assertEqual(proposals, {})
        content = "The product was cleared by the FDA. The clearance reference is RG-AUTH-001."
        accepted, _ = self.extract(content, {
            "DOC-004": proposal(AUTH, "The product was cleared by the FDA."),
            "DOC-004-DETAILS": proposal("The clearance reference is RG-AUTH-001."),
        })
        self.assertEqual(list(accepted), ["DOC-004", "DOC-004-DETAILS"])
        submitted = "We filed an application for this product."
        accepted, _ = self.extract(submitted, {"DOC-004": proposal("Submission in progress", submitted)})
        self.assertIn("DOC-004", accepted)

    def test_each_multiselect_item_needs_evidence_and_child_needs_parent(self):
        text = "We handle Medical images. Image quality metadata is collected."
        proposals, notice = self.extract(text, {
            "CYB-002": proposal(["Medical images", "Other"], "We handle Medical images."),
            "CYB-002-OTHER": proposal("Image quality metadata is collected."),
        })
        self.assertEqual(set(proposals), {"CYB-002"})
        self.assertEqual(proposals["CYB-002"]["value"], ["Medical images"])
        self.assertTrue(notice)
        with self.assertRaises(ValueError):
            self.extract(text, {}, source="other-turn")

    def test_explicit_multiselect_exclusions_keep_supported_items(self):
        for wording in ("excluding", "except", "without", "but not"):
            with self.subTest(wording=wording):
                source = f"We handle Medical images, {wording} Device or system logs."
                status = "Our cybersecurity risk assessment was completed."
                facts, notice = self.extract(f"{source} {status}", {
                    "CYB-002": proposal(["Medical images", "Device or system logs"], source),
                    "CYB-001": proposal("Yes", status),
                })
                self.assertEqual(facts["CYB-002"]["value"], ["Medical images"])
                self.assertEqual(facts["CYB-002"]["quote"], source)
                self.assertEqual(facts["CYB-001"]["value"], "Yes")
                self.assertTrue(notice)
        explicit = "We do not handle Device or system logs, but we handle Medical images."
        accepted, _ = self.extract(explicit, {
            "CYB-002": proposal(["Device or system logs", "Medical images"], explicit),
        })
        self.assertEqual(accepted["CYB-002"]["value"], ["Medical images"])
        included = "We handle Medical images and Device or system logs."
        accepted, _ = self.extract(f"{included} Device or system logs are not used.", {
            "CYB-002": proposal(["Device or system logs", "Medical images"], included),
        })
        self.assertEqual(accepted["CYB-002"]["value"], ["Medical images"])

    def test_trial_permission_is_not_general_authorization(self):
        trial = "The product was approved for use in a clinical trial only."
        no_market = "The product was approved for a clinical trial and does not have marketing authorization."
        marketed = "The product received FDA marketing clearance after a clinical trial."
        for text, expected in (
            (trial, False), (no_market, False), (marketed, True),
            ("The product holds marketing authorization in Canada.", True),
            ("The product was approved, but only for use in a trial.", False),
        ):
            with self.subTest(text=text):
                accepted, _ = self.extract(text, {"DOC-004": proposal(AUTH, text)})
                self.assertEqual(bool(accepted), expected)

    def test_cybersecurity_template_and_future_work_do_not_prove_completion(self):
        for text in ("Our cybersecurity risk assessment template is available.",
                     "We completed a cybersecurity risk assessment template.",
                     "We expect our cybersecurity risk assessment to be completed next month.",
                     "Our cybersecurity risk assessment is scheduled for next month."):
            for status in ("Yes", "No", "In progress"):
                with self.subTest(text=text, status=status):
                    accepted, _ = self.extract(text, {"CYB-001": proposal(status, text)})
                    self.assertEqual(accepted, {})

    def test_cybersecurity_completion_and_work_already_begun(self):
        for text, status in (
            ("We performed our cybersecurity risk assessment last week.", "Yes"),
            ("Our cybersecurity risk assessment has been completed.", "Yes"),
            ("We began the cybersecurity risk assessment.", "In progress"),
            ("Our cybersecurity risk assessment is underway.", "In progress"),
            ("Our cybersecurity risk assessment has started.", "In progress"),
        ):
            with self.subTest(text=text, status=status):
                other = "We will update our technical documentation next month."
                message = f"{text} {other}"
                for quote in (text, message):
                    accepted, _ = self.extract(message, {"CYB-001": proposal(status, quote)})
                    self.assertEqual(accepted["CYB-001"]["value"], status)
                wrong = "Yes" if status == "In progress" else "In progress"
                accepted, _ = self.extract(text, {"CYB-001": proposal(wrong, text)})
                self.assertEqual(accepted, {})


class D25ReviewTests(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(str(CHAT_APP), default_timeout=30).run()
        self.app.session_state.d23_mode = True
        self.app.session_state.d25_mode = True
        self.app.run()

    def submit(self, text):
        self.app.chat_input(key="d25-message").set_value(text).run()
        self.assertFalse(self.app.exception)

    def click(self, label):
        next(button for button in self.app.button if button.label == label).click().run()
        self.assertFalse(self.app.exception)

    def test_conflicting_cyber_status_preserves_confirmed_value_and_hazard_review(self):
        adapter = self.app.session_state.d25_adapter
        adapter.save_answer("CYB-001", "Unknown")
        completed = "Our cybersecurity risk assessment was completed."
        underway = "Our cybersecurity risk assessment is in progress."
        hazard = "Delayed review may postpone referral."
        with patch.object(chat_llm, "_request_extraction", return_value={
            "source_id": "1", "candidates": {
                "CYB-001": proposal("Yes", completed), "RCD-002": proposal(hazard),
            },
        }) as request:
            self.submit(f"{completed} {underway} {hazard}")
            request.assert_called_once()
        self.assertEqual(adapter.get_answers(), {"CYB-001": "Unknown"})
        self.assertEqual(set(self.app.session_state.d25_conversation["pending"]), {"RCD-002"})
        self.assertTrue(any("conflicting cybersecurity risk assessment statuses" in w.value for w in self.app.info))
        self.click("Confirm proposal")
        self.assertEqual(adapter.get_answers(), {"CYB-001": "Unknown", "RCD-002": hazard})

    def conditional_draft(self):
        state = self.app.session_state
        state.d25_adapter.save_answer("CYB-002", ["Medical images", "Other"])
        quote = "The other data are fictional image quality scores."
        with patch.object(chat_llm, "_request_extraction", return_value={
            "source_id": "1", "candidates": {"CYB-002-OTHER": proposal(quote)},
        }):
            self.submit(quote)
        self.proposal_draft().set_value("Manufacturer-edited quality indices").run()
        return quote

    def proposal_draft(self):
        return next(w for w in self.app.text_area if (w.key or "").startswith("d25-proposal-"))

    def test_conditional_draft_survives_navigation_and_is_excluded_from_backup(self):
        quote = self.conditional_draft()
        previous_key = self.proposal_draft().key
        self.click("Back to D2.4")
        self.click("Continue with gaps")
        self.click("Confirm continue with gaps")
        self.assertNotEqual(self.proposal_draft().key, previous_key)
        self.assertEqual(self.proposal_draft().value, "Manufacturer-edited quality indices")
        self.assertTrue(any(quote in element.value for element in self.app.text))
        self.assertTrue(any("User correction" in c.value for c in self.app.caption))
        with patch.object(st, "download_button", wraps=st.download_button) as downloads:
            self.app.run()
        raw = next(call.kwargs["data"] for call in downloads.call_args_list
                   if call.args[0] == "Download Profile v3 (D2.1–D2.5)")
        self.assertEqual(json.loads(raw)["risk_documentation"], {"CYB-002": ["Medical images", "Other"]})
        self.assertTrue(any("D2.6 Preliminary Regulatory Readiness Assessment" in w.value for w in self.app.markdown))
        self.click("Confirm proposal")
        state = self.app.session_state
        self.assertEqual(state.d25_adapter.get_answers()["CYB-002-OTHER"], "Manufacturer-edited quality indices")
        self.assertEqual(state.d25_conversation["drafts"], {})

    def test_rejection_discards_edited_conditional_draft(self):
        self.conditional_draft()
        self.click("Reject proposal")
        state = self.app.session_state
        self.assertEqual(state.d25_conversation["drafts"], {})
        self.assertEqual(state.d25_conversation["pending"], {})
        self.assertNotIn("CYB-002-OTHER", state.d25_adapter.get_answers())

    def test_manual_parent_edit_invalidates_pending_child_even_if_still_applicable(self):
        self.conditional_draft()
        state = self.app.session_state
        revision = state.get("d25_revision", 0)
        self.app.selectbox(key=f"d25-review-question-{revision}").select("CYB-002").run()
        self.app.multiselect(key=f"d25-review-CYB-002-{revision}").set_value(["Other"]).run()
        self.click("Confirm Risk Documentation answer")
        self.assertEqual(state.d25_adapter.get_answers(), {"CYB-002": ["Other"]})
        self.assertIn("CYB-002-OTHER", state.d25_adapter.active_fields())
        self.assertEqual(state.d25_conversation["pending"], {})
        self.assertEqual(state.d25_conversation["drafts"], {})
        self.assertFalse(any(b.label == "Confirm proposal" for b in self.app.button))

    def test_parent_then_child_review_edit_conflict_and_reject(self):
        state = self.app.session_state
        adapter = state.d25_adapter
        adapter.save_answer("CYB-002", ["Medical images"])
        parent = "We handle Medical images and Other data."
        child = "The other data are fictional image quality scores."
        with patch.object(chat_llm, "_request_extraction", return_value={
            "source_id": "1", "candidates": {
                "CYB-002": proposal(["Medical images", "Other"], parent),
                "CYB-002-OTHER": proposal(child),
            }
        }):
            self.submit(f"{parent} {child}")
        self.assertEqual(adapter.get_answers(), {"CYB-002": ["Medical images"]})
        self.assertTrue(any("differs from your confirmed answer" in w.value for w in self.app.warning))
        self.assertEqual(sum(b.label == "Confirm proposal" for b in self.app.button), 1)
        self.click("Confirm proposal")
        self.assertNotIn("CYB-002-OTHER", adapter.get_answers())
        draft = next(w for w in self.app.text_area if (w.key or "").startswith("d25-proposal-"))
        draft.set_value("Corrected by the manufacturer").run()
        self.assertTrue(any("User correction" in c.value for c in self.app.caption))
        self.click("Confirm proposal")
        self.assertEqual(adapter.get_answers()["CYB-002-OTHER"], "Corrected by the manufacturer")
        self.assertFalse(any(b.label == "Confirm proposal" for b in self.app.button))
        self.assertEqual(state.d25_conversation["turns"][0]["decisions"]["CYB-002-OTHER"], "User correction confirmed")

        revised = "We handle only Medical images."
        with patch.object(chat_llm, "_request_extraction", return_value={
            "source_id": "2", "candidates": {"CYB-002": proposal(["Medical images"], revised)}
        }):
            self.submit(revised)
        self.click("Reject proposal")
        self.assertIn("CYB-002-OTHER", adapter.get_answers())

    def test_503_retry_one_turn_and_one_confirmation(self):
        error = RuntimeError("Service unavailable")
        error.code = 503
        original = "Risk-management process is established."
        with patch.object(chat_llm, "_request_extraction", side_effect=[error, {
            "source_id": "1", "candidates": {"RCD-001": proposal("Yes", original)}
        }]) as request:
            self.submit(original)
            self.click("Retry last Risk Documentation response")
        self.assertEqual(request.call_count, 2)
        self.assertEqual(request.call_args_list[0], request.call_args_list[1])
        state = self.app.session_state
        self.assertEqual(len(state.d25_conversation["turns"]), 1)
        self.assertEqual(state.d25_adapter.get_answers(), {})
        self.click("Confirm proposal")
        self.assertEqual(state.d25_adapter.get_answers(), {"RCD-001": "Yes"})
        self.assertFalse(any("proposal" in b.label.lower() for b in self.app.button))

    def test_navigation_clears_retry_eligibility_without_losing_turn(self):
        error = RuntimeError("Service unavailable")
        error.code = 429
        with patch.object(chat_llm, "_request_extraction", side_effect=error) as request:
            self.submit("Fictional RetinaGuard technical documentation is available.")
            self.click("Back to D2.4")
            self.click("Continue with gaps")
            self.click("Confirm continue with gaps")
        request.assert_called_once()
        self.assertEqual(len(self.app.session_state.d25_conversation["turns"]), 1)
        self.assertFalse(any(b.label == "Retry last Risk Documentation response" for b in self.app.button))
