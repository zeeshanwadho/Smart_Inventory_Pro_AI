# language: Python, file: tests/test_cloud_secrets.py, target: Smart Inventory Pro — deployment secrets tests
"""Tests for loading keys from Streamlit's secret store (cloud deployments)."""
import os

import pytest
import streamlit as st

from src import cloud_secrets

ALL_VARS = ("OPENAI_API_KEY", "OPENAI_MODEL", "GEMINI_API_KEY",
            "GEMINI_MODEL", "AI_PROVIDER", "SIP_JWT_SECRET")


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for var in ALL_VARS:
        monkeypatch.delenv(var, raising=False)
    yield


def test_secrets_populate_environment(monkeypatch):
    monkeypatch.setattr(st, "secrets", {
        "GEMINI_API_KEY": "AQ.cloud-key",
        "AI_PROVIDER": "gemini",
        "SIP_JWT_SECRET": "cloud-secret",
    }, raising=False)
    cloud_secrets.load_cloud_secrets()
    assert os.environ["GEMINI_API_KEY"] == "AQ.cloud-key"
    assert os.environ["AI_PROVIDER"] == "gemini"
    assert os.environ["SIP_JWT_SECRET"] == "cloud-secret"


def test_existing_environment_variable_wins(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "from-env")
    monkeypatch.setattr(st, "secrets", {"GEMINI_API_KEY": "from-secrets"}, raising=False)
    cloud_secrets.load_cloud_secrets()
    assert os.environ["GEMINI_API_KEY"] == "from-env"


def test_blank_secret_values_are_ignored(monkeypatch):
    monkeypatch.setattr(st, "secrets", {"GEMINI_API_KEY": "   "}, raising=False)
    cloud_secrets.load_cloud_secrets()
    assert "GEMINI_API_KEY" not in os.environ


def test_missing_secrets_file_is_silent(monkeypatch):
    """Local runs have no secrets file — load() must never raise."""
    class MissingSecrets:
        def get(self, *args, **kwargs):
            raise FileNotFoundError("no secrets file here")

    monkeypatch.setattr(st, "secrets", MissingSecrets(), raising=False)
    cloud_secrets.load_cloud_secrets()   # must not raise
    assert "GEMINI_API_KEY" not in os.environ
