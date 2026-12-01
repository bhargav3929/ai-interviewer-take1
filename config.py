import os
import sys

from dotenv import load_dotenv

load_dotenv(".env")


def _get_setting(name: str) -> str | None:
    if "streamlit" not in sys.modules:
        return os.getenv(name)

    from streamlit.runtime.scriptrunner import get_script_run_ctx

    if get_script_run_ctx(suppress_warning=True) is None:
        return os.getenv(name)

    import streamlit as st
    from streamlit.errors import StreamlitSecretNotFoundError

    try:
        secret = st.secrets.get(name)
    except StreamlitSecretNotFoundError:
        secret = None
    return secret or os.getenv(name)


GROQ_API_KEY = _get_setting("GROQ_API_KEY")
BEY_API_KEY = _get_setting("BEY_API_KEY")
GEMINI_API_KEY = _get_setting("GEMINI_API_KEY")
DATABASE_URL = _get_setting("DATABASE_URL")

if not GROQ_API_KEY:
    raise ValueError(
        "GROQ_API_KEY is missing. Copy .env.example to .env and paste your free key from console.groq.com."
    )
