"""
CyberMind v2 — Streamlit Multi-Page Application Entry Point
"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Ensure project root is on path
sys.path.insert(0, str(Path(__file__).parent))

from backend.config.settings import PROMPTS_DIR, get_settings
from backend.embeddings.factory import create_embeddings
from backend.extraction.ioc_extractor import IOCExtractor
from backend.ingestion.chunker import SemanticChunker
from backend.ingestion.processor import DocumentProcessor
from backend.knowledge_graph.graph import KnowledgeGraph
from backend.llm.factory import create_llm
from backend.rag.pipeline import RAGPipeline
from backend.services.chat_service import ChatService
from backend.services.document_service import DocumentService
from backend.services.ioc_service import IOCService
from backend.services.summary_service import SummaryService
from backend.summarization.summarizer import Summarizer
from backend.vectorstore.factory import create_vector_store

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="CyberMind v2",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS ───────────────────────────────────────────────────────────────────────
css_path = Path(__file__).parent / "static" / "style.css"
if not css_path.exists():
    css_path = Path(__file__).parent.parent / "static" / "style.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)



# ── Component initialization ──────────────────────────────────────────────────
@st.cache_resource(show_spinner="🔄 Initializing CyberMind v2…")
def init_components():
    s = get_settings()
    embeddings = create_embeddings(s.embedding_model)
    vector_store = create_vector_store(
        backend=s.vectorstore_backend,
        dimension=embeddings.dimension,
        index_dir=s.vectorstore_path,
    )
    llm = create_llm(settings=s)
    knowledge_graph = KnowledgeGraph()

    rag = RAGPipeline(embeddings=embeddings, vector_store=vector_store, llm=llm, settings=s)

    processor = DocumentProcessor()
    chunker = SemanticChunker(
        chunk_size=s.chunk_size,
        chunk_overlap=s.chunk_overlap,
    )
    doc_service = DocumentService(
        processor=processor,
        chunker=chunker,
        embeddings=embeddings,
        vector_store=vector_store,
        knowledge_graph=knowledge_graph,
        hybrid_searcher=rag.hybrid_searcher,
        settings=s,
    )
    chat_service = ChatService(rag_pipeline=rag, history_limit=s.chat_history_limit)
    ioc_service = IOCService(extractor=IOCExtractor(), knowledge_graph=knowledge_graph)
    summary_service = SummaryService(
        summarizer=Summarizer(llm=llm, prompts_dir=PROMPTS_DIR)
    )
    return {
        "settings": s,
        "embeddings": embeddings,
        "vector_store": vector_store,
        "llm": llm,
        "knowledge_graph": knowledge_graph,
        "doc_service": doc_service,
        "chat_service": chat_service,
        "ioc_service": ioc_service,
        "summary_service": summary_service,
    }


# ── Session state defaults ────────────────────────────────────────────────────
def _init_session():
    defaults = {
        "chat_history": [],
        "iocs_found": {},
        "uploaded_files_list": [],
        "documents_loaded": False,
        "query_history": [],
        "components": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_session()

# Initialize components once
if st.session_state.components is None:
    st.session_state.components = init_components()

comps = st.session_state.components

# ── Import and render the dashboard ──────────────────────────────────────────
from frontend.pages.main_dashboard import render_main_dashboard

render_main_dashboard(comps)
