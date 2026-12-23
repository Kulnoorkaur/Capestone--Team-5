import json
import streamlit as st

from app.deliverable_2.questionnaires.risk_documentation import (
    render_risk_documentation,
    FIELD_LABELS,
)
from app.deliverable_3.risk_validation import (
    is_missing,
    validate_risk_documentation,
)


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="AI Regulatory Readiness Platform",
    layout="wide"
)


# ============================================================
# HEADER
# ============================================================

st.caption("IMAGING AI | REGULATORY GUIDANCE")

st.title("AI Regulatory Readiness Platform")

st.info(
    "Complete the risk, cybersecurity, and documentation "
    "questionnaire. The information collected will support "
    "subsequent regulatory pathway assessment."
)


# ============================================================
# QUESTIONNAIRE
# ============================================================

profile = render_risk_documentation()


# ============================================================
# PROFILE PREVIEW
# ============================================================

st.divider()

if st.button("Preview Risk and Documentation Profile", type="primary"):

    issues = validate_risk_documentation(profile)

    st.session_state["risk_profile"] = profile.copy()

    st.session_state["risk_validation_issues"] = issues


# ============================================================
# PROFILE SUMMARY
# ============================================================

if "risk_profile" in st.session_state:

    saved_profile = st.session_state["risk_profile"]

    issues = st.session_state["risk_validation_issues"]

    st.divider()

    st.subheader("Risk and Documentation Profile Summary")

    if issues:

        st.warning("manual regulatory review required")

        st.markdown("### Information Requiring Attention")

        for issue in issues:

            st.write(
                f"**{issue['field']} ({issue['field_id']}):** "
                f"{issue['issue']}"
            )

    else:

        st.success(
            "All currently required profile information "
            "has been provided."
        )

    # Display profile information

    st.markdown("### Product Risk and Documentation Information")

    for field_id, response in saved_profile.items():

        label = FIELD_LABELS.get(field_id)

        if label is None:
            label = field_id.replace("-", " ").title()

        if is_missing(response):

            display_value = "Not provided"

        elif isinstance(response, list):

            display_value = ", ".join(response)

        else:

            display_value = response

        st.write(f"**{label}:** {display_value}")

    st.caption(
        "This is a preliminary information-completeness "
        "assessment only. No regulatory classification, "
        "compliance, or readiness determination has been performed."
    )

    # ========================================================
    # JSON EXPORT
    # ========================================================

    export_data = {
        "profile": saved_profile,
        "validation": {
            "manual_review_required": len(issues) > 0,
            "issues": issues
        }
    }

    json_data = json.dumps(
        export_data,
        indent=4,
        ensure_ascii=False
    )

    st.download_button(
        label="Download Risk and Documentation Profile",
        data=json_data,
        file_name="risk_documentation_profile.json",
        mime="application/json"
    )