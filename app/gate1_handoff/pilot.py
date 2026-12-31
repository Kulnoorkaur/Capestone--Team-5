"""Offline Streamlit preview of a draft Gate 1 evidence request."""

from pathlib import Path
import sys

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.gate1_handoff.contract import DISCLAIMER, IDENTITY_FIELDS, build_draft, serialize, validate_uploads


def main():
    st.set_page_config(page_title="Gate 1 Evidence-Request Pilot")
    st.title(DISCLAIMER)

    backup = st.file_uploader("Chat Buddy confirmed profile v3", type="json")
    profile = st.file_uploader("D2.6 integrated profile", type="json")
    assessment = st.file_uploader("D2.6 decision trees and issues", type="json")
    manifest = st.file_uploader("D2.6 assessment export manifest (optional)", type="json")
    if not all((backup, profile, assessment)):
        return

    try:
        inputs = validate_uploads(
            backup.getvalue(), profile.getvalue(), assessment.getvalue(),
            manifest.getvalue() if manifest is not None else None,
        )
    except (ValueError, OSError) as error:
        st.error(str(error))
        return
    provenance = inputs["provenance"]
    if provenance["status"] == "unverified":
        st.warning("Unverified assessment provenance. These files cannot be tied to one D2.6 run.")
    else:
        st.text(f"Both JSON files match manifest run {provenance['assessment_run_id']}.")
        st.caption("The manifest checks file integrity and is unsigned.")

    declared_version = provenance.get("manifest", {}).get("declared_software_version")
    if declared_version:
        st.text(f"Software version declared at D2.6 export: {declared_version}")
    else:
        st.caption("No export-time software version declaration is available for comparison.")
    confirmed = inputs["confirmed_profile"]
    st.text(f"Recorded product name and version: {confirmed['product']['PIP-001']}")
    with st.expander("Confirmed manufacturer profile"):
        st.json(confirmed)
    st.caption("D2.4 document references are manufacturer assertions. Evidence review is required separately.")
    st.subheader("Handoff identity")
    st.caption("Enter the identifiers and versions from your records. They are separate from the confirmed answers.")
    with st.form("gate1-identity"):
        identity = {key: st.text_input(label) for key, label in IDENTITY_FIELDS.items()}
        reviewed = st.checkbox("I checked these identifiers and versions against both profiles.")
        submitted = st.form_submit_button("Preview draft request")

    # Only show output from this submission. A changed upload cannot reuse an old draft.
    if not submitted:
        return
    if not reviewed:
        st.warning("Check the supplied identifiers and versions before previewing the request.")
        return
    try:
        package = build_draft(inputs, identity)
    except (ValueError, OSError) as error:
        st.error(str(error))
        return
    criteria = package["draft"]["criteria"]
    if any(row["assertion_conflicts"] for row in criteria.values()):
        st.warning("Some assessed facts differ from the confirmed profile. See the affected criteria for review.")
    for criterion_id, row in criteria.items():
        with st.expander(f"{criterion_id} · {row['label']}"):
            st.write(row["state"])
            st.text("Missing evidence: " + (", ".join(row["missing_evidence_ids"]) or "None requested"))
            st.text("Unresolved inputs: " + (", ".join(
                field["path"] for field in row["candidate_assertion_gaps"]
            ) or "None identified"))
            if row["assertion_conflicts"]:
                st.json(row["assertion_conflicts"])
            if row["remediation"]:
                st.json(row["remediation"])
    st.download_button("Download draft evidence-request package", serialize(package),
                       "gate1_draft_evidence_request.json", "application/json", on_click="ignore")


if __name__ == "__main__":
    main()
