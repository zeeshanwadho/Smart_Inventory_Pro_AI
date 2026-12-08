# language: Python, file: src/cloud_secrets.py, target: Streamlit Community Cloud / any secrets.toml deployment
"""Load deployment secrets from Streamlit's secret store into ``os.environ``.

Streamlit Community Cloud injects API keys through ``st.secrets``
(``.streamlit/secrets.toml`` on the platform), not through ``.env``. This
module runs before ``src.auth`` reads ``SIP_JWT_SECRET`` and before
``src.ai_assistant`` reads the AI keys, so local (.env) and cloud (secrets)
setups share one code path.

Rules:
- An existing environment variable always wins (nothing already set is touched).
- A missing secrets file is the normal local situation and is ignored silently.
- Values are coerced to str — TOML strings, ints or bools all become env vars.
"""
import os

SECRET_VARS = (
    "OPENAI_API_KEY",
    "OPENAI_MODEL",
    "GEMINI_API_KEY",
    "GEMINI_MODEL",
    "AI_PROVIDER",
    "SIP_JWT_SECRET",
)


def load_cloud_secrets():
    try:
        import streamlit as st

        secrets = st.secrets          # raises FileNotFoundError when no file exists
        for var in SECRET_VARS:
            if os.environ.get(var):
                continue              # env var / .env already provides it
            try:
                value = secrets.get(var)
            except Exception:
                value = None
            if value is not None and str(value).strip():
                os.environ[var] = str(value)
    except Exception:
        # Local run without any secrets file: .env / process env covers it.
        pass
