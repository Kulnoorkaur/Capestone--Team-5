"""Manual conversational review and confirmation for D2.5."""

import streamlit as st

from app.chatbot.d25_adapter import D25AnswerAdapter


def render_d25_chat(*, tools):
    state = st.session_state
    if "d25_adapter" not in state:
        state.d25_adapter = D25AnswerAdapter()
    adapter = state.d25_adapter
    st.subheader("D2.5 — Risk Documentation")
    st.caption("Confirmed D2.5 answers are available in this session. Profile backups currently cover D2.1–D2.4.")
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
    current = answers.get(selected)
    if field.kind == "text":
        draft = st.text_area("Draft answer", value=current or "", key=key)
    elif field.kind == "select":
        index = field.options.index(current) if current in field.options else None
        draft = st.selectbox("Draft answer", field.options, index=index, key=key)
    else:
        draft = st.multiselect("Draft answer", field.options, default=current or [], key=key)

    if any(child.parent == selected and child.field_id in answers
           and not child.active({**answers, selected: draft}) for child in fields.values()):
        st.caption("Confirming this change removes follow-up answers that no longer apply.")
    if st.button("Confirm Risk Documentation answer", key=f"{key}-confirm"):
        try:
            adapter.save_answer(selected, draft)
        except ValueError as error:
            st.error(str(error))
        else:
            state.d25_revision = revision + 1
            st.rerun()

    st.caption(f"Risk Documentation progress · {len(answers)}/{len(fields)} applicable answers recorded")
    findings = adapter.validate()
    with st.expander(f"Risk Documentation validation findings · {len(findings)}"):
        if findings:
            st.dataframe(findings, hide_index=True)
        else:
            st.caption("No findings from the shared D2.5 completeness validator.")
