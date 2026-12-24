"""
CyberMind v2 — Streamlit application entry point.

All per-render work (page config, CSS injection, session defaults, component
wiring, dashboard render) lives in ``main()`` so it re-runs on every Streamlit
rerun. Streamlit only re-executes the *entry-point* script each rerun; when
this module is imported by ``app.py`` its body runs once, so ``app.py`` must
call ``main()`` itself on every rerun. Running ``streamlit run
frontend/streamlit_app.py`` directly (Makefile / Docker) hits the
``__main__`` guard below.
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Ensure project root is on path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.bootstrap import Components, build_components  # noqa: E402
from frontend.views.main_dashboard import render_main_dashboard  # noqa: E402

CSS_FILE = Path(__file__).parent / "static" / "style.css"


@st.cache_resource(show_spinner="🔄 Initializing CyberMind v2…")
def init_components() -> Components:
    """Built once, shared by every session of this process."""
    return build_components()


def _init_session() -> None:
    defaults = {
        "chat_history": [],
        "query_history": [],
        "ioc_analysis": None,
        "summary": None,
        "ingest_messages": [],
    }
    for k, v in defaults.items():
        st.session_state.setdefault(k, v)


def main() -> None:
    """Full render pass. Runs top-to-bottom on every Streamlit rerun."""
    st.set_page_config(
        page_title="CyberMind v2",
        page_icon="🛡️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    css = CSS_FILE.read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    _init_session()
    render_main_dashboard(init_components())


if __name__ == "__main__":
    main()
