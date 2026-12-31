"""Manufacturer workflow launcher with independent Streamlit destinations."""

from dataclasses import dataclass
import os
from urllib.parse import urlsplit

import streamlit as st


TITLE = "AI Regulatory Readiness Platform"
DISCLAIMER = (
    "This platform provides preliminary regulatory guidance and draft evidence-preparation support. "
    "Outputs require verification by qualified reviewers and do not constitute regulatory approval."
)


@dataclass(frozen=True)
class Stage:
    title: str
    description: str
    link_label: str
    url_variable: str
    command: str
    steps: tuple[str, ...]


STAGES = (
    Stage(
        title="Product Information",
        description="Complete the product questionnaires and review AI-suggested information in Chat Buddy.",
        link_label="Open Chat Buddy",
        url_variable="CHAT_BUDDY_URL",
        command="PYTHONPATH=. python -m streamlit run app/chatbot/chat_app.py --server.port 8502",
        steps=(
            "Review and explicitly confirm each AI suggestion you want in your product profile.",
            "Download the **confirmed v3 profile (D2.1–D2.5)**. Save it to restore confirmed answers "
            "or take it to Regulatory Assessment.",
        ),
    ),
    Stage(
        title="Regulatory Assessment",
        description="Generate preliminary assessments for Health Canada, FDA, EU MDR, and EU AI Act.",
        link_label="Open D2.6 Regulatory Assessment",
        url_variable="D26_ASSESSMENT_URL",
        command="python -m streamlit run app/deliverable_2/integration/run_integrated_profile.py --server.port 8503",
        steps=(
            "Upload the confirmed v3 profile, review the preview, and choose **Use this profile**.",
            "Review your input sources, complete the **scope inputs**, and acknowledge "
            "**product/version consistency** before evaluating.",
            "Download both JSON outputs: the **integrated profile** and the **four decision trees + issues**. "
            "If available, download the **optional assessment manifest** from that same run.",
        ),
    ),
    Stage(
        title="Gate 1 Evidence Preparation",
        description="Prepare a draft Gate 1 evidence-request package from your confirmed and assessed information.",
        link_label="Open Gate 1 Handoff Pilot",
        url_variable="GATE1_HANDOFF_URL",
        command="python -m streamlit run app/gate1_handoff/pilot.py --server.port 8504",
        steps=(
            "Upload the **confirmed v3 profile**, **both D2.6 JSON outputs**, and the "
            "**assessment manifest** when available. Without a manifest, assessment provenance is unverified.",
            "Enter and confirm the **product and software identifiers and versions** and the "
            "product and AI-function record IDs.",
            "Preview all **nine Gate 1 criteria** and download the **draft evidence-request package**. "
            "All nine criteria remain subject to reviewer evaluation.",
        ),
    ),
)


def application_url(value: str) -> str | None:
    """Accept explicit browser URLs without embedded user information."""
    url = value.strip()
    if not url or any(character.isspace() or ord(character) < 33 or ord(character) == 127
                      for character in url) or "\\" in url:
        return None
    try:
        result = urlsplit(url)
        port = result.port
    except ValueError:
        return None
    if (
        result.scheme not in {"http", "https"}
        or not result.hostname
        or result.username is not None
        or result.password is not None
        or port == 0
    ):
        return None
    return url


def render_stage(number: int, stage: Stage) -> None:
    configured = os.environ.get(stage.url_variable, "")
    url = application_url(configured)
    with st.container(border=True):
        st.header(f"{number}. {stage.title}")
        st.write(stage.description)
        st.markdown("\n".join(f"{index}. {step}" for index, step in enumerate(stage.steps, start=1)))
        if url is not None:
            st.link_button(stage.link_label, url, type="primary")
        else:
            if configured.strip():
                st.warning(f"{stage.url_variable} must be an HTTP or HTTPS app URL without embedded credentials.")
            st.caption("Run this application separately from the repository root, then open the URL Streamlit displays.")
            st.code(stage.command, language="bash")


def main() -> None:
    st.set_page_config(page_title=TITLE, layout="centered")
    st.title(TITLE)
    st.write(
        "Organize manufacturer product information, explore preliminary regulatory requirements, "
        "and prepare draft evidence requests."
    )
    st.info(DISCLAIMER)
    st.caption("Workflow: Product Information → Regulatory Assessment → Gate 1 Evidence Preparation")
    st.caption("Each application opens separately. Download and upload the indicated files to move between stages.")
    for number, stage in enumerate(STAGES, start=1):
        render_stage(number, stage)


if __name__ == "__main__":
    main()
