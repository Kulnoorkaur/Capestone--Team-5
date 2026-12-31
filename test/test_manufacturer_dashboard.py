"""Offline checks for the manufacturer launcher and its navigation boundaries."""

from pathlib import Path
import shlex

import pytest
from streamlit.testing.v1 import AppTest


ROOT = Path(__file__).resolve().parents[1]
ENTRY_POINT = ROOT / "app/manufacturer_dashboard/dashboard.py"
URLS = {
    "CHAT_BUDDY_URL": "https://intake.example.test/tools",
    "D26_ASSESSMENT_URL": "https://assessment.example.test/",
    "GATE1_HANDOFF_URL": "http://127.0.0.1:8504",
}


@pytest.fixture(autouse=True)
def clear_configured_links(monkeypatch):
    for key in URLS:
        monkeypatch.delenv(key, raising=False)


def run_dashboard():
    app = AppTest.from_file(str(ENTRY_POINT)).run()
    assert not app.exception
    return app


def test_workflow_order_disclaimer_and_manual_transfer():
    app = run_dashboard()
    assert [heading.value for heading in app.title] == ["AI Regulatory Readiness Platform"]
    assert [heading.value for heading in app.header] == [
        "1. Product Information",
        "2. Regulatory Assessment",
        "3. Gate 1 Evidence Preparation",
    ]
    assert app.info[0].value == (
        "This platform provides preliminary regulatory guidance and draft evidence-preparation support. "
        "Outputs require verification by qualified reviewers and do not constitute regulatory approval."
    )
    copy = " ".join(item.value for item in app.markdown)
    assert "Organize manufacturer product information" in copy
    assert "Complete the product questionnaires and review AI-suggested information" in copy
    assert "Health Canada, FDA, EU MDR, and EU AI Act" in copy
    assert "Prepare a draft Gate 1 evidence-request package" in copy
    for instruction in (
        "explicitly confirm each AI suggestion",
        "confirmed v3 profile",
        "Use this profile",
        "scope inputs",
        "product/version consistency",
        "integrated profile",
        "four decision trees + issues",
        "assessment manifest",
        "product and software identifiers and versions",
        "nine Gate 1 criteria",
        "draft evidence-request package",
        "remain subject to reviewer evaluation",
    ):
        assert instruction in copy
    assert not app.get("progress")
    assert not app.checkbox
    assert "stage complete" not in copy.lower()


def test_configured_links_use_only_supplied_destinations(monkeypatch):
    for key, value in URLS.items():
        monkeypatch.setenv(key, value)
    app = run_dashboard()
    assert [(link.proto.label, link.proto.url) for link in app.get("link_button")] == [
        ("Open Chat Buddy", URLS["CHAT_BUDDY_URL"]),
        ("Open D2.6 Regulatory Assessment", URLS["D26_ASSESSMENT_URL"]),
        ("Open Gate 1 Handoff Pilot", URLS["GATE1_HANDOFF_URL"]),
    ]
    assert not app.get("code")


def test_missing_links_show_existing_standalone_entry_points():
    app = run_dashboard()
    assert not app.get("link_button")
    paths = []
    ports = []
    for command in app.get("code"):
        args = shlex.split(command.proto.code_text)
        if args[0] == "PYTHONPATH=.":
            args.pop(0)
        assert args[:4] == ["python", "-m", "streamlit", "run"]
        paths.append(args[4])
        assert (ROOT / args[4]).is_file()
        assert args[5] == "--server.port"
        ports.append(int(args[6]))
    assert paths == [
        "app/chatbot/chat_app.py",
        "app/deliverable_2/integration/run_integrated_profile.py",
        "app/gate1_handoff/pilot.py",
    ]
    assert len(set(ports)) == 3


@pytest.mark.parametrize("invalid", [
    "/relative", "https://", "ftp://example.test", "https://demo:token@example.test", "https://example.test:80000",
])
def test_invalid_configuration_never_creates_a_link(monkeypatch, invalid):
    monkeypatch.setenv("CHAT_BUDDY_URL", invalid)
    monkeypatch.setenv("GATE1_HANDOFF_URL", URLS["GATE1_HANDOFF_URL"])
    app = run_dashboard()
    assert [link.proto.url for link in app.get("link_button")] == [URLS["GATE1_HANDOFF_URL"]]
    assert len(app.get("code")) == 2
    assert len(app.warning) == 1
    assert "CHAT_BUDDY_URL" in app.warning[0].value
    assert invalid not in app.warning[0].value


def test_launcher_has_no_manufacturer_inputs_or_session_data():
    app = run_dashboard()
    for current in (app, app.run(), run_dashboard()):
        for element in ("file_uploader", "text_input", "text_area", "chat_input", "form", "download_button"):
            assert not current.get(element)
        state = current.session_state
        values = state.to_dict() if hasattr(type(state), "to_dict") else state.filtered_state
        assert not values
