"""
CyberMind: RAG-based Threat Intelligence Assistant
Main Streamlit Application Entry Point
Authors: Naveen R (22PC22), Yuthish P (22PC40)
"""

import streamlit as st
from pathlib import Path
import sys

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from utils.document_processor import DocumentProcessor
from utils.vector_store import VectorStore
from utils.ner_extractor import NERExtractor
from utils.llm_handler import LLMHandler
from utils.summarizer import Summarizer
from ui.dashboard import render_dashboard

# ── Page Config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="CyberMind",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Load Custom CSS ───────────────────────────────────────────────────────────
css_path = Path(__file__).parent / "static" / "style.css"
if css_path.exists():
    with open(css_path, encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)

# ── Session State Init ────────────────────────────────────────────────────────
def init_session():
    defaults = {
        "vector_store": None,
        "doc_processor": None,
        "ner_extractor": None,
        "llm_handler": None,
        "summarizer": None,
        "documents_loaded": False,
        "chat_history": [],
        "iocs_found": {},  # Changed from [] to {} since extract() returns dict
        "uploaded_files_list": [],
        "current_tab": "chat",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

init_session()

# ── Initialize Components ─────────────────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def load_components():
    doc_proc   = DocumentProcessor()
    vec_store  = VectorStore()
    ner        = NERExtractor()
    llm        = LLMHandler()
    summ       = Summarizer()
    return doc_proc, vec_store, ner, llm, summ

with st.spinner("🔄 Initialising CyberMind components…"):
    (
        st.session_state.doc_processor,
        st.session_state.vector_store,
        st.session_state.ner_extractor,
        st.session_state.llm_handler,
        st.session_state.summarizer,
    ) = load_components()

# ── Render Main Dashboard ─────────────────────────────────────────────────────
render_dashboard()
