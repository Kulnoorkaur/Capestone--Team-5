"""Offline checks for the opt-in proposed scope conversation."""

import json
from pathlib import Path
from unittest.mock import patch

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from app.chatbot import chat_llm
from app.chatbot.d26_scope import (
    AI_ACT, FLAG, MARKETS, PATHWAY, ROLES, STAGE, ScopeConversation, ScopeProposal,
    applicable_fields, propose_from_text, validate_scope_answer,
)
from app.chatbot.d26_scope_chat import ACTIVE_KEY, STATE_KEY
from app.deliverable_2.integration.scope_fields import SCOPE_FIELDS
from app.unified_platform.services.d26 import D26AssessmentService


ENTRY = Path(__file__).resolve().parents[1] / "app/chatbot/chat_app.py"


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)
    with (
        patch.object(chat_llm, "get_gemini_client", side_effect=AssertionError("No Gemini calls")) as gemini,
        patch.object(D26AssessmentService, "assess", side_effect=AssertionError("No assessment")) as assess,
    ):
        yield
        gemini.assert_not_called()
        assess.assert_not_called()


def click(app, label):
    next(button for button in app.button if button.label == label).click().run()
    assert not app.exception


def reply(app, message):
    next(widget for widget in app.chat_input if widget.placeholder == "Reply about this scope question").set_value(
        message
    ).run()
    assert not app.exception


def current_question(app, field_id):
    questions = [item.value for item in app.text if any(
        item.value.startswith(f"{item_field.id} — ") for item_field in SCOPE_FIELDS
    )]
    assert questions[-1] == f"{field_id} — {next(f.label for f in SCOPE_FIELDS if f.id == field_id)}"
    assert sum(widget.placeholder == "Reply about this scope question" for widget in app.chat_input) == 1


def enter(monkeypatch):
    monkeypatch.setenv(FLAG, "1")
    app = AppTest.from_file(str(ENTRY), default_timeout=40).run()
    assert STATE_KEY not in app.session_state
    click(app, "Try experimental D2.6 scope questions")
    assert app.session_state[ACTIVE_KEY]
    current_question(app, MARKETS)
    return app


def test_feature_disabled_by_default():
    app = AppTest.from_file(str(ENTRY), default_timeout=40).run()
    assert not app.exception
    assert STATE_KEY not in app.session_state
    assert not any("experimental D2.6" in button.label for button in app.button)


def test_scope_contract_uses_original_options_and_rejects_unanswered_placeholders():
    assert [(f.id, f.label, f.kind, f.options) for f in SCOPE_FIELDS] == [
        (MARKETS, "Which target markets?", "multiselect", ("Canada", "United States", "European Union", "Unknown")),
        (ROLES, "Manufacturer/provider/deployer roles, locations, EU use", "text", ()),
        (STAGE, "Product development/deployment stage", "select",
         ("Select an option", "Research only", "Validation/testing", "Premarket",
          "Marketed/clinical deployment", "Unknown")),
        (PATHWAY, "FDA class/product-code/predicate and EU MDR class/NB evidence", "text", ()),
        (AI_ACT, "AI Act Art. 6(1) Annex I AND third-party-assessment analysis", "text", ()),
    ]
    for field, invalid in ((MARKETS, []), (MARKETS, ["France"]), (STAGE, "Select an option"), (ROLES, " ")):
        with pytest.raises(ValueError):
            validate_scope_answer(field, invalid)
    assert validate_scope_answer(MARKETS, ["Canada", "Unknown"]) == ["Canada", "Unknown"]


def test_extraction_is_conservative_and_applicability_stays_framework_specific():
    assert propose_from_text(MARKETS, "We plan to launch in Canada and the EU.") == ["Canada", "European Union"]
    assert propose_from_text(MARKETS, "We plan to launch in Canada but not the US") is None
    assert propose_from_text(STAGE, "We are currently in validation.") == "Validation/testing"
    assert propose_from_text(STAGE, "Premarket or validation") is None
    assert propose_from_text(STAGE, "I don't know") == "Unknown"
    reference = "FDA reviewer memo fictional-1. No authorization decision yet."
    assert propose_from_text(PATHWAY, reference) == reference
    assert applicable_fields(["Canada"]) == (MARKETS, ROLES, STAGE)
    assert applicable_fields(["United States"]) == (MARKETS, ROLES, STAGE, PATHWAY)
    assert applicable_fields(["European Union"]) == (MARKETS, ROLES, STAGE, PATHWAY, AI_ACT)
    assert AI_ACT in applicable_fields(["Unknown"])


def test_conversation_review_edit_reject_skip_and_unknown(monkeypatch):
    app = enter(monkeypatch)
    scope = app.session_state[STATE_KEY]
    assert not app.session_state.questionnaire_bridge.get_product_profile()
    reply(app, "We are targeting Canada and the European Union.")
    assert scope.proposal.value == ["Canada", "European Union"]
    assert not scope.confirmed
    click(app, "Reject scope proposal")
    assert len(scope.rejected) == 1 and not scope.confirmed
    current_question(app, MARKETS)
    reply(app, "We plan to launch in Canada and the EU.")
    next(widget for widget in app.multiselect if widget.label == "Scope answer").set_value(["Canada"])
    assert not scope.confirmed
    click(app, "Confirm scope answer")
    assert scope.confirmed == {MARKETS: ["Canada"]}
    current_question(app, ROLES)
    click(app, "Return to product conversation")
    assert not app.session_state.get(ACTIVE_KEY)
    click(app, "Try experimental D2.6 scope questions")
    assert scope.confirmed == {MARKETS: ["Canada"]}
    current_question(app, ROLES)
    click(app, "Skip scope question for now")
    current_question(app, STAGE)
    reply(app, "I don't know")
    assert STAGE not in scope.confirmed
    click(app, "Confirm scope answer")
    assert scope.confirmed[STAGE] == "Unknown"
    assert ROLES in scope.deferred and ROLES not in scope.confirmed
    assert PATHWAY not in scope.active_fields() and AI_ACT not in scope.active_fields()
    assert not any(widget.placeholder == "Reply about this scope question" for widget in app.chat_input)
    click(app, "Resume INT-002")
    current_question(app, ROLES)
    reply(app, "Fictional Canadian manufacturer.")
    click(app, "Confirm scope answer")
    assert scope.confirmed[ROLES] == "Fictional Canadian manufacturer."
    assert scope.next_field() is None
    click(app, "Edit INT-001")
    reply(app, "United States and EU")
    click(app, "Confirm scope answer")
    current_question(app, PATHWAY)
    reply(app, "Unknown: reviewer evidence unavailable.")
    click(app, "Confirm scope answer")
    current_question(app, AI_ACT)
    reply(app, "Not available")
    click(app, "Confirm scope answer")
    assert scope.confirmed[AI_ACT] == "Unknown" and scope.next_field() is None


def test_market_correction_reopens_dependent_scope_without_saving_suggestions():
    scope = ScopeConversation(
        None, confirmed={MARKETS: ["United States"], PATHWAY: "US memo"},
        editing=MARKETS,
    )
    with pytest.raises(ValueError, match="current scope proposal"):
        scope.confirm(MARKETS, ["European Union"])
    scope.proposal = ScopeProposal(MARKETS, ["European Union"], "EU")
    scope.confirm(MARKETS, ["European Union"])
    assert scope.confirmed == {MARKETS: ["European Union"]}
    assert scope.revision == 1


def test_profile_v3_excludes_scope_and_restore_clears_session_scope(monkeypatch):
    app = enter(monkeypatch)
    reply(app, "Canada")
    with patch.object(st, "download_button", wraps=st.download_button) as downloads:
        next(button for button in app.button if button.label == "Confirm scope answer").click().run()
    assert not app.exception
    payload = next(call.kwargs["data"] for call in downloads.call_args_list
                   if call.args[0] == "Download Profile v3 (D2.1–D2.5)")
    backup = json.loads(payload)
    assert backup["version"] == 3
    assert set(backup) == {"schema", "version", "product", "ai_function", "algorithms",
                           "dataset_evidence", "risk_documentation"}
    assert "INT-001" not in payload
    app.file_uploader[0].set_value(("confirmed.json", payload.encode(), "application/json")).run()
    assert STATE_KEY in app.session_state
    next(button for button in app.button if button.label == "Restore combined profile").click().run()
    assert STATE_KEY not in app.session_state and ACTIVE_KEY not in app.session_state
    assert not app.exception


def test_new_assessment_clears_scope_and_sessions_are_isolated(monkeypatch):
    first = enter(monkeypatch)
    first.session_state.questionnaire_bridge.save_answer("PIP-001", "Fictional Imaging AI 1.0")
    first.run()
    reply(first, "Canada")
    click(first, "Confirm scope answer")
    assert first.session_state[STATE_KEY].confirmed == {MARKETS: ["Canada"]}

    second = enter(monkeypatch)
    assert not second.session_state.questionnaire_bridge.get_product_profile()
    assert second.session_state[STATE_KEY].product_label is None
    assert not second.session_state[STATE_KEY].confirmed
    assert first.session_state[STATE_KEY].confirmed == {MARKETS: ["Canada"]}

    click(first, "Start New Assessment")
    assert STATE_KEY not in first.session_state and ACTIVE_KEY not in first.session_state
    assert not first.session_state.questionnaire_bridge.get_product_profile()
