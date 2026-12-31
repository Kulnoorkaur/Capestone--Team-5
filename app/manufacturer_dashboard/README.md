# Manufacturer dashboard

The dashboard is a starting page for three separate Streamlit applications. It guides manufacturers through confirmed product information, a preliminary assessment and a draft Gate 1 evidence request. See the [architecture report](ARCHITECTURE.md) for the integration decision.

## Launch and configure

From the repository root, run the dashboard with the repository's Streamlit dependency.

```sh
python -m streamlit run app/manufacturer_dashboard/dashboard.py --server.port 8501
```

Set these environment variables in the **dashboard process** to the browser-accessible URLs of the separately running apps.

| Environment variable | Destination |
| --- | --- |
| `CHAT_BUDDY_URL` | Chat Buddy product intake |
| `D26_ASSESSMENT_URL` | D2.6 preliminary regulatory assessment |
| `GATE1_HANDOFF_URL` | Gate 1 handoff pilot |

Use full HTTP or HTTPS URLs without embedded credentials. When developing on your own machine, these can be the local Streamlit URLs. In Codespaces or a hosted environment, use the actual forwarded or deployed URLs supplied by the environment. The launcher validates URL format and does not probe reachability. If a variable is absent or invalid, the corresponding card displays a launch command instead of a link.

Start each app in a separate terminal from the repository root with its existing dependencies. The example ports avoid conflicts when running all four processes.

```sh
PYTHONPATH=. python -m streamlit run app/chatbot/chat_app.py --server.port 8502
python -m streamlit run app/deliverable_2/integration/run_integrated_profile.py --server.port 8503
python -m streamlit run app/gate1_handoff/pilot.py --server.port 8504
```

Chat Buddy's existing Gemini setup is needed for live extraction in Chat Buddy. Configure those credentials in the Chat Buddy environment only. The dashboard itself uses no credentials and makes no Gemini requests.

## File transfer and fictional demonstration

1. **Product Information.** Use fictional information such as **Fictional Imaging AI 1.0**, or restore a fictional confirmed v3 backup. In Chat Buddy, review and explicitly confirm the facts you want to retain. Download the confirmed v3 JSON. Use the fixture workflow documented in the [Gate 1 acceptance report](../gate1_handoff/ACCEPTANCE.md) for an offline demonstration without live extraction.
2. **Regulatory Assessment.** Upload the v3 file to D2.6. Review the preview, click **Use this profile**, check the input sources, complete the scope inputs and acknowledge product/version consistency as prompted. Evaluate and save both JSON downloads. If you enable the optional manifest, save it with the two JSON files from that same run.
3. **Gate 1 Evidence Preparation.** Upload the confirmed v3 file and both D2.6 JSONs. Attach the matching manifest when available. Enter and confirm the product and software identifiers and versions, plus the product and AI-function record IDs. Preview the nine criteria and download the draft evidence-request package. No manufacturer action in the dashboard substitutes for reviewer evaluation.

The apps manage their own sessions and validation. The launcher collects no files, stores no manufacturer data, and has no completion tracking or automatic transfers. Reloading the launcher does not restore another app's session. Save confirmed profiles and assessment files for recovery. If an upstream input changes, export the revised profile, accept it in D2.6, reevaluate, and use the new outputs for a fresh draft. Keep the original file bytes for manifest matching. A missing manifest leaves provenance unverified.

This platform provides preliminary regulatory guidance and draft evidence-preparation support. Outputs require verification by qualified reviewers and do not constitute regulatory approval.

## Manual browser acceptance checklist

Run the four commands above in separate terminals. On your own machine, configure the launcher with these local examples. In a remote environment, substitute the actual browser-accessible URLs.

```sh
export CHAT_BUDDY_URL=http://127.0.0.1:8502
export D26_ASSESSMENT_URL=http://127.0.0.1:8503
export GATE1_HANDOFF_URL=http://127.0.0.1:8504
```

- [ ] Open the dashboard on port 8501. Check readability at desktop and narrow widths, stage order, and the preliminary-use disclaimer.
- [ ] Follow **Open Chat Buddy**. Verify the configured destination and that the dashboard remains available. Use a fictional confirmed profile or controlled extraction. Verify explicit confirmation and save the v3 JSON.
- [ ] Follow **Open D2.6 Regulatory Assessment**. Upload and accept the v3 file, review source choices, supply scope inputs and acknowledge consistency. Evaluate, inspect the four frameworks, and save the two JSONs and optional manifest from the same run.
- [ ] Follow **Open Gate 1 Handoff Pilot**. Upload the saved files, confirm the identity and version declarations, preview nine criteria, and save the draft evidence-request package.
- [ ] Refresh one app and verify the saved files support the documented recovery path. Verify that changes to active D2.6 inputs hide stale downloads and that an edited assessment fails manifest matching.
- [ ] Restart the launcher with one URL missing and one invalid. Verify the affected cards show copyable standalone commands.

AppTest covers navigation labels and rendered destinations, confirmation and upload controls inside each app, and the fictional D2.6-to-Gate 1 data handoff. HTTP smoke checks can establish server availability. Browser tabs, forwarded routing, and actual file transfers require the manual checks above.
