"""Conversational extraction and explicit confirmation for D2.5."""

import streamlit as st

from app.chatbot.chat_llm import extract_d25_candidates
from app.chatbot.d25_adapter import D25AnswerAdapter


def _answer_widget(field, value, key):
    if field.kind == "text":
        return st.text_area("Draft answer", value=value or "", key=key)
    if field.kind == "select":
        index = field.options.index(value) if value in field.options else None
        return st.selectbox("Draft answer", field.options, index=index, key=key)
    return st.multiselect("Draft answer", field.options, default=value or [], key=key)


def _review_impact(field_id, draft, fields, answers):
    if any(child.parent == field_id and child.field_id in answers
           and not child.active({**answers, field_id: draft}) for child in fields.values()):
        st.caption("Confirming this change removes follow-up answers that no longer apply.")


def _submit(adapter, conversation, turn):
    conversation.update(pending={}, drafts={}, retry=None, notice="")
    try:
        pending, notice = extract_d25_candidates(
            turn["message"], source_id=turn["source"], target_field=turn["target"], adapter=adapter,
            product_context=turn["product_context"],
        )
    except Exception as error:
        status = getattr(error, "code", None) or getattr(error, "status_code", None)
        if str(status) in {"429", "500", "502", "503", "504"} or isinstance(error, (TimeoutError, ConnectionError)):
            conversation["retry"] = turn
            conversation["notice"] = "Gemini is temporarily unavailable. Your response is saved in this conversation."
        else:
            conversation["notice"] = "Gemini could not extract answers. Your response is saved and manual entry is available."
    else:
        conversation["pending"] = pending
        conversation["notice"] = notice or ("" if pending else "No supported Risk Documentation answers were found.")


def _reconcile(adapter, conversation, *, excluded=()):
    """Keep a child only while its parent is confirmed or pending with a trigger."""
    prospective = adapter.get_answers()
    kept = {}
    for field_id, field in adapter.field_definitions().items():
        candidate = conversation["pending"].get(field_id)
        if candidate and field_id not in excluded and field.active(prospective):
            prospective[field_id] = candidate["value"]
            kept[field_id] = candidate
    conversation["pending"] = kept
    drafts = conversation.setdefault("drafts", {})
    for identity in drafts.keys() - {(candidate["source_id"], field_id) for field_id, candidate in kept.items()}:
        del drafts[identity]


def _superseded_fields(field_id, fields, *, parent_value_changed):
    if not parent_value_changed:
        return (field_id,)
    return (field_id, *(child.field_id for child in fields.values() if child.parent == field_id))


def _render_conversation(adapter, selected, fields, answers, revision):
    state = st.session_state
    navigation = state.get("ux_navigation_revision", 0)
    context = (navigation, revision, selected)
    bridge = state.get("questionnaire_bridge")
    confirmed = bridge.get_questionnaire_answers("D2.1") if bridge else {}
    product_context = {key: confirmed[key][:500] for key in ("PIP-001", "PIP-002")
                       if isinstance(confirmed.get(key), str)}
    conversation = state.setdefault("d25_conversation", {"turns": [], "pending": {}, "retry": None, "notice": ""})
    render_d25_history()
    if conversation["notice"]:
        st.info(conversation["notice"])
    retry = conversation["retry"]
    if retry and (retry["context"] != context or retry["product_context"] != product_context):
        conversation["retry"] = retry = None
    if retry and st.button(
        "Retry last Risk Documentation response", key=f"d25-retry-{navigation}-{revision}-{retry['source']}",
    ):
        _submit(adapter, conversation, retry)
        st.rerun()

    pending = conversation["pending"]
    drafts = conversation.setdefault("drafts", {})
    for field_id, candidate in pending.items():
        field = fields.get(field_id)
        if field is None or (field.parent in pending):
            continue
        identity = (candidate["source_id"], field_id)
        key = f"d25-proposal-{navigation}-{revision}-{candidate['source_id']}-{field_id}"
        with st.expander(f"Proposed answer · {field.label}", expanded=True):
            st.write("Proposed value", candidate["value"])
            st.caption(f"Manufacturer quote · turn {candidate['source_id']}")
            st.text(candidate["quote"])
            if field_id in answers:
                st.warning("This proposal differs from your confirmed answer. Confirm explicitly to replace it.")
                st.write("Confirmed answer", answers[field_id])
            draft = _answer_widget(field, drafts.get(identity, candidate["value"]), key)
            edited = draft != candidate["value"]
            if edited:
                drafts[identity] = draft
            else:
                drafts.pop(identity, None)
            if edited:
                st.caption("User correction. The manufacturer quote supports the original proposal.")
            _review_impact(field_id, draft, fields, answers)
            confirm, reject = st.columns(2)
            if confirm.button("Confirm proposal", key=f"{key}-confirm"):
                try:
                    adapter.save_answer(field_id, draft)
                except ValueError as error:
                    st.error(str(error))
                else:
                    candidate_turn = conversation["turns"][int(candidate["source_id"]) - 1]
                    candidate_turn.setdefault("decisions", {})[field_id] = (
                        "User correction confirmed" if edited else "Proposal confirmed"
                    )
                    _reconcile(adapter, conversation, excluded=_superseded_fields(
                        field_id, adapter.field_definitions(), parent_value_changed=edited,
                    ))
                    conversation["retry"] = None
                    state.d25_revision = revision + 1
                    st.rerun()
            if reject.button("Reject proposal", key=f"{key}-reject"):
                _reconcile(adapter, conversation, excluded=(field_id,))
                st.rerun()
    if any(field_id not in fields or fields[field_id].parent in pending for field_id in pending):
        st.caption("Follow-up proposals are available after you confirm the applicable parent answer.")
    message = st.chat_input("Describe your Risk Documentation", max_chars=8000, key="d25-message")
    if message:
        turn = {"source": str(len(conversation["turns"]) + 1), "message": message,
                "target": selected, "context": context, "product_context": product_context}
        conversation["turns"].append(turn)
        _submit(adapter, conversation, turn)
        st.rerun()


def render_d25_history():
    for turn in st.session_state.get("d25_conversation", {}).get("turns", ()):
        with st.chat_message("user"):
            st.text(turn["message"])
            for field_id, decision in turn.get("decisions", {}).items():
                st.caption(f"{field_id} · {decision}")


def render_d25_chat(*, tools, show_standalone_handoff=True):
    state = st.session_state
    if "d25_adapter" not in state:
        state.d25_adapter = D25AnswerAdapter()
    adapter = state.d25_adapter
    st.subheader("D2.5 — Risk Documentation")
    st.caption("Version 3 profile backups include confirmed Risk Documentation answers.")
    answers = adapter.get_answers()
    fields = adapter.active_fields()
    revision = state.get("d25_revision", 0)
    next_field = adapter.next_field()
    choices = tuple(fields)
    with tools:
        selected = st.selectbox(
            "Risk Documentation question", choices,
            index=choices.index(next_field) if next_field else 0,
            format_func=lambda key: (
                f"{fields[key].group} · {fields[key].label} · "
                f"{'Confirmed' if key in answers else 'Unanswered'}"
            ),
            key=f"d25-review-question-{revision}",
        )
        if answers:
            st.write("Confirmed Risk Documentation answers")
            st.json(answers, expanded=False)

    field = fields[selected]
    with st.chat_message("assistant"):
        st.caption(field.group)
        st.write(field.prompt)
        if selected in answers:
            st.caption("Confirmed answer")
            st.write(answers[selected])
        else:
            st.caption("Unanswered. Confirm the draft to record it.")

    key = f"d25-review-{selected}-{revision}"
    draft = _answer_widget(field, answers.get(selected), key)
    _review_impact(selected, draft, fields, answers)
    if st.button("Confirm Risk Documentation answer", key=f"{key}-confirm"):
        try:
            adapter.save_answer(selected, draft)
        except ValueError as error:
            st.error(str(error))
        else:
            if "d25_conversation" in state:
                conversation = state.d25_conversation
                _reconcile(adapter, conversation, excluded=_superseded_fields(
                    selected, adapter.field_definitions(), parent_value_changed=draft != answers.get(selected),
                ))
                conversation["retry"] = None
            state.d25_revision = revision + 1
            st.rerun()

    _render_conversation(adapter, selected, fields, answers, revision)
    st.caption(f"Risk Documentation progress · {len(answers)}/{len(fields)} applicable answers recorded")
    findings = adapter.validate()
    with st.expander(f"Risk Documentation validation findings · {len(findings)}"):
        if findings:
            st.dataframe(findings, hide_index=True)
        else:
            st.caption("No findings from the shared D2.5 completeness validator.")
    if show_standalone_handoff:
        st.markdown(
            "**Continue to D2.6**\n\n"
            "Review and confirm your applicable answers, then download **Profile v3 (D2.1–D2.5)** "
            "from the sidebar. Open the **D2.6 Preliminary Regulatory Readiness Assessment** app, "
            "upload the downloaded profile, and review the imported information before generating "
            "the preliminary assessment."
        )
