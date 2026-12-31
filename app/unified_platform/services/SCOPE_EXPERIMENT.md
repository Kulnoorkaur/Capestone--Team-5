# Experimental Chat Buddy D2.6 scope

The five integration-only fields are **proposed and pending team approval**. They are separate from the D2.1–D2.5 owner questionnaires.

## Enable the preview

The feature is disabled by default. To enable it for a Chat Buddy process, run from the repository root:

```sh
CHAT_BUDDY_EXPERIMENTAL_D26_SCOPE=1 PYTHONPATH=. python -m streamlit run app/chatbot/chat_app.py
```

Only the exact value `1` enables the development preview. Then choose **Try experimental D2.6 scope questions** in the conversation. Earlier questionnaires do not need to be complete. **Return to product conversation** brings back the previous product-intake view. The standalone D2.6 assessment stays available through its existing entry point.

## Scope and confirmation

- [Shared scope field definitions](../../deliverable_2/integration/scope_fields.py) preserve the existing five IDs, labels, options, field types and prompts from the standalone form. The standalone form still renders all five fields. Chat Buddy rejects empty input and the existing select placeholder as confirmations; the standalone form's values are untouched.
- The [scope adapter](../../chatbot/d26_scope.py) asks about markets, roles/locations, and development stage first. Conversation routing offers FDA/EU MDR evidence for declared United States or EU markets and AI Act context for the EU. Unknown or unresolved markets leave both evidence prompts available. This routing only narrows questions for the preview. It does not determine legal applicability or change the standalone assessment rules.
- The [chat view](../../chatbot/d26_scope_chat.py) presents one current question per turn. Plain language is matched locally for explicit market lists and common development-stage descriptions. Ambiguous or unsupported categorical statements prompt clarification or manual selection. Text responses are carried forward as manufacturer assertions. Neither a pathway nor authorization is inferred. No Gemini use is added to this stage.
- The user may edit a proposed value before choosing **Confirm scope answer**, reject it without saving it, or skip the question. Explicit Unknown counts as recorded but remains distinguishable from missing. **Review & Edit** can reopen a recorded or skipped question. Confirmed fields are not automatically re-asked. A changed market selection reopens related evidence questions and clears their prior confirmations. Every successful confirmation advances the scope revision for future snapshot consumers.
- Confirmed answers, pending proposals, rejected proposals and skipped fields are separate session-only state. Returning to product intake preserves the experiment for the same recorded product label. Changing that label is detected on scope entry or rendering. Profile restoration or a new assessment reset clears the experiment. Profile v3 continues to contain only D2.1–D2.5, with no additional import or export artifact.

This phase neither invokes D2.6 nor produces a scope snapshot, assessment, readiness claim, regulatory approval, or Gate 1 handoff. The team still needs to approve the proposed fields, confirmation and market-routing rules, and how confirmed scope should be tied to an assessed product/version before connecting the service.
