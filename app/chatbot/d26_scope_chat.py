"""Experimental D2.6 scope turns inside the existing Chat Buddy conversation."""

import streamlit as st

from app.chatbot.d26_scope import (
    AI_ACT, FIELDS, MARKETS, PATHWAY, ScopeConversation, ScopeProposal, propose_from_text,
)


STATE_KEY = "d26_scope_conversation"
ACTIVE_KEY = "d26_scope_active"


def clear_scope():
    st.session_state.pop(STATE_KEY, None)
    st.session_state.pop(ACTIVE_KEY, None)


def current_scope(product_label):
    scope = st.session_state.get(STATE_KEY)
    if scope is None or scope.product_label != product_label:
        previous_turn = scope.turn if scope is not None else -1
        scope = ScopeConversation(product_label, turn=previous_turn + 1)
        st.session_state[STATE_KEY] = scope
    return scope


def _value_widget(definition, key, value=None):
    if definition.kind == "text":
        return st.text_area("Scope answer", value=value or "", placeholder=definition.placeholder, key=key)
    if definition.kind == "multiselect":
        return st.multiselect("Scope answer", definition.options, default=value or [], key=key)
    return st.selectbox(
        "Scope answer", definition.options,
        index=definition.options.index(value) if value in definition.options else 0, key=key,
    )


def render_scope_chat(scope, *, tools):
    st.subheader("Experimental D2.6 scope")
    with st.chat_message("assistant"):
        st.text(
            "I can ask a few additional questions about your intended markets and regulatory context. "
            "These questions are proposed and still require team approval."
        )
        st.caption("Scope answers are session-only. This experiment does not run a regulatory assessment.")
    for role, text in scope.transcript:
        with st.chat_message(role):
            st.text(text)

    with tools:
        st.write("Experimental scope answers")
        for field_id in scope.active_fields():
            if field_id in scope.confirmed:
                st.text(f"{field_id} · Confirmed")
                st.write(scope.confirmed[field_id])
            elif field_id in scope.deferred:
                st.caption(f"{field_id} · Skipped / missing")
            if field_id in scope.confirmed or field_id in scope.deferred:
                label = "Edit" if field_id in scope.confirmed else "Resume"
                if st.button(f"{label} {field_id}", key=f"d26-scope-edit-{field_id}-{scope.turn}"):
                    scope.editing = field_id
                    scope.proposal = None
                    scope.turn += 1
                    st.rerun()

    field_id = scope.next_field()
    if field_id is None:
        with st.chat_message("assistant"):
            if scope.deferred:
                st.text("I’ve asked the proposed scope questions. You can resume skipped questions in Review & Edit.")
            else:
                st.text("Your applicable proposed scope answers are recorded for this session.")
        return

    definition = FIELDS[field_id]
    key = f"d26-scope-{field_id}-{scope.turn}"
    with st.chat_message("assistant"):
        st.text(f"{field_id} — {definition.label}")
        if definition.placeholder:
            st.caption(definition.placeholder)
        if field_id in (PATHWAY, AI_ACT):
            st.caption("Share information you already have. You can record Unknown if evidence is unavailable.")

    proposal = scope.proposal
    if proposal is not None:
        st.caption("Proposed scope answer. Edit it if needed, then confirm or reject it.")
        with st.form(f"{key}-review"):
            value = _value_widget(definition, f"{key}-edited", proposal.value)
            if field_id == MARKETS and any(item in scope.confirmed for item in (PATHWAY, AI_ACT)):
                st.caption("Changing confirmed markets will reopen related evidence questions.")
            confirm = st.form_submit_button("Confirm scope answer")
            reject = st.form_submit_button("Reject scope proposal")
        if confirm:
            try:
                scope.confirm(field_id, value)
            except ValueError as error:
                st.error(str(error))
            else:
                scope.transcript.append(("assistant", f"{field_id} confirmed."))
                st.rerun()
        if reject:
            scope.rejected.append(proposal)
            scope.proposal = None
            scope.turn += 1
            scope.transcript.append(("assistant", "I discarded the proposal. You can try again or skip for now."))
            st.rerun()
        return

    message = st.chat_input("Reply about this scope question", key=f"{key}-chat", max_chars=8000)
    if message and message.strip():
        scope.transcript.extend((("assistant", f"{field_id} — {definition.label}"), ("user", message)))
        value = propose_from_text(field_id, message)
        if value is None:
            scope.transcript.append(("assistant", "I couldn’t match that to a single supported answer or market list. "
                                                   "Please clarify or use the choices below."))
        else:
            scope.proposal = ScopeProposal(field_id, value, message)
        scope.turn += 1
        st.rerun()
    with st.form(f"{key}-manual"):
        value = _value_widget(definition, f"{key}-draft", scope.confirmed.get(field_id))
        review = st.form_submit_button("Review scope answer")
        skip = st.form_submit_button("Skip scope question for now")
    if review:
        if value in ("", [], "Select an option"):
            st.warning("Enter a scope answer or skip this question for now.")
        else:
            scope.proposal = ScopeProposal(field_id, value, "Manual entry")
            scope.turn += 1
            st.rerun()
    if skip:
        if field_id not in scope.confirmed:
            scope.deferred.add(field_id)
        scope.editing = None
        scope.turn += 1
        st.rerun()
