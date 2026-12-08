# language: Python, file: tests/test_app_ui.py, target: Smart Inventory Pro — app integration tests
"""End-to-end UI test: login -> AI Assistant page -> suggested question -> friendly error.

Runs the real app.py in Streamlit's AppTest harness with no API key configured,
proving the chat flow degrades gracefully instead of crashing.
"""
import pytest
from pathlib import Path
from streamlit.testing.v1 import AppTest

from src import database


@pytest.fixture()
def app(tmp_path, monkeypatch):
    # Keep the integration run off the real inventory.db and off any real
    # AI key loaded from .env — this suite must never hit the network.
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "ui.db")
    for var in ("OPENAI_API_KEY", "OPENAI_MODEL", "GEMINI_API_KEY",
                "GEMINI_MODEL", "AI_PROVIDER"):
        monkeypatch.delenv(var, raising=False)
    at = AppTest.from_file(Path(__file__).resolve().parent.parent / "app.py", default_timeout=60)
    at.run()
    assert not at.exception, f"app crashed at startup: {at.exception}"
    return at


def login(at):
    at.text_input(key="login_username").set_value("admin")
    at.text_input(key="login_password").set_value("Admin123!")
    at.button[0].click()
    at.run()
    assert not at.exception, f"app crashed at login: {at.exception}"
    return at


def test_login_and_navigation_still_work(app):
    at = login(app)
    # Sidebar navigation carries all six sections, including the assistant.
    nav = at.radio[0]
    assert nav.options == ["◫   Overview", "▦   Products", "♧   Suppliers",
                           "⇄   Purchases & Sales", "▤   Reports", "✦   AI Assistant"]
    for page in ["Overview", "Products", "Suppliers", "Purchases & Sales", "Reports"]:
        nav.set_value(page)
        at.run()
        assert not at.exception, f"{page} crashed: {at.exception}"


def test_assistant_page_renders_and_suggested_question_degrades_friendly(app):
    at = login(app)
    at.radio[0].set_value("AI Assistant")
    at.run()
    assert not at.exception, f"assistant page crashed: {at.exception}"
    joined = "\n".join(str(m.value) for m in at.markdown)
    assert "AI Inventory Assistant" in joined
    assert "NO AI KEY SET" in joined
    assert "SUGGESTED QUESTIONS" in joined

    # Fire a suggested question with no API key: friendly error bubble, no crash.
    at.button(key="chat_chip_Low Stock Products").click()
    at.run()
    assert not at.exception, f"chat crashed: {at.exception}"
    joined = "\n".join(str(m.value) for m in at.markdown)
    assert "No AI key configured" in joined

    # The user's question is kept in history.
    assert "Which products are low in stock?" in joined

    # Clear conversation resets the thread.
    for button in at.button:
        if "Clear conversation" in (button.label or ""):
            button.click()
            break
    at.run()
    assert not at.exception, f"clear crashed: {at.exception}"
    joined = "\n".join(str(m.value) for m in at.markdown)
    assert "Which products are low in stock?" not in joined
