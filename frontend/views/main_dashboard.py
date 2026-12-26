"""
CyberMind v2 — Main Dashboard
Streamlit multi-tab layout: chat, IOC extraction, summaries, analytics and graph.

Report text, file names and extracted indicators come from untrusted documents:
escape them with ``_safe`` before they reach markdown or HTML.
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from typing import Any

import pandas as pd
import streamlit as st

from backend.bootstrap import Components
from backend.ingestion.processor import DocumentError
from backend.rag.pipeline import RAGResult


def _safe(text: Any) -> str:
    """Make text display literally inside st.markdown (HTML and markdown escaped)."""
    escaped = html.escape(str(text))
    return re.sub(r"([\\`*_{}\[\]()#+\-!|~$:>])", lambda m: f"&#{ord(m.group())};", escaped)


def _answer_markdown(text: str) -> str:
    """Keep an answer's formatting, but not "$5M to $10M" as LaTeX or remote images.

    Answers quote untrusted reports; an image URL would be fetched just by viewing it.
    """
    return re.sub(
        r"(```.*?(?:```|$)|`[^`\n]*`)|(\$|!(?=\[))",
        lambda m: m.group(1) or "\\" + m.group(2),
        text,
        flags=re.DOTALL,
    )


def render_main_dashboard(comps: Components) -> None:
    _render_header(comps)
    _render_sidebar(comps)

    tab_chat, tab_ioc, tab_summary, tab_analytics, tab_graph, tab_docs, tab_settings, tab_about = (
        st.tabs(
            [
                "🤖 Threat Chat",
                "🔍 IOC Extraction",
                "📋 Summarize",
                "📊 Analytics",
                "🕸️ Threat Graph",
                "📁 Documents",
                "⚙️ Settings",
                "ℹ️ About",
            ]
        )
    )

    with tab_chat:
        _render_chat_tab(comps)
    with tab_ioc:
        _render_ioc_tab(comps)
    with tab_summary:
        _render_summary_tab(comps)
    with tab_analytics:
        _render_analytics_tab(comps)
    with tab_graph:
        _render_graph_tab(comps)
    with tab_docs:
        _render_docs_tab(comps)
    with tab_settings:
        _render_settings_tab(comps)
    with tab_about:
        _render_about_tab(comps)


# ── Header ────────────────────────────────────────────────────────────────────
def _render_header(comps: Components) -> None:
    llm = comps.llm
    sources = comps.vector_store.get_sources()

    st.markdown(
        f"""
    <div class="cm-header">
        <div class="cm-logo-box">🛡️</div>
        <div class="cm-header-text">
            <h1 class="cm-title">
                CyberMind <span class="cm-version">v2.0 Enterprise</span>
            </h1>
            <p class="cm-subtitle">AI-Powered Cyber Threat Intelligence & RAG Analysis Platform</p>
        </div>
        <div class="cm-header-stats">
            <span class="cm-stat-pill">
                <span class="cm-live-dot"></span> 🤖 {_safe(llm.provider_name)} · {_safe(llm.model_name)}
            </span>
            <span class="cm-stat-pill">
                📦 {len(sources)} docs ({sum(sources.values()):,} chunks)
            </span>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )


# ── Sidebar ───────────────────────────────────────────────────────────────────
def _render_sidebar(comps: Components) -> None:
    vs = comps.vector_store
    s = comps.settings

    with st.sidebar:
        st.markdown("## 📂 Threat Report Upload")
        uploaded = st.file_uploader(
            "Upload CTI Reports",
            type=[ext.lstrip(".") for ext in s.allowed_extensions],
            accept_multiple_files=True,
            help="Supports PDF, TXT, Markdown (Mandiant, CISA, CrowdStrike formats)",
        )

        col1, col2 = st.columns(2)
        with col1:
            process_btn = st.button("⚡ Process", type="primary", width="stretch")
        with col2:
            clear_btn = st.button("🗑️ Clear DB", width="stretch")

        if clear_btn:
            comps.doc_service.clear()
            st.session_state.chat_history = []
            st.session_state.query_history = []
            st.session_state.ioc_analysis = None
            st.session_state.summary = None
            st.session_state.ingest_messages = [("success", "✅ Database cleared.")]
            st.rerun()

        if process_btn:
            if uploaded:
                _ingest_documents(uploaded, comps)
                st.rerun()  # the header above already shows the old document count
            else:
                st.session_state.ingest_messages = [("warning", "Choose a file to upload first.")]

        # Kept in the session so the outcome survives the rerun, until the next action
        for kind, message in st.session_state.ingest_messages:
            getattr(st, kind)(message)

        # Status panel
        st.divider()
        st.markdown("### 📊 Engine Status")

        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Documents", len(vs.get_sources()))
        with col_b:
            st.metric("Chunks", vs.count)

        llm = comps.llm
        if llm.is_available():
            st.caption(f"🟢 **Model:** {_safe(llm.provider_name)} · {_safe(llm.model_name)}")
        else:
            st.caption(f"🔴 **Model:** {_safe(llm.provider_name)} · {_safe(llm.model_name)}")
            st.caption(f"{_safe(llm.last_error)}. Answers are extracted from the documents.")

        if not vs.is_ready:
            st.info(
                "Upload threat intelligence reports to activate deep RAG search.",
                icon="💡",
            )

        # Retrieval settings (read by the chat tab through their keys)
        st.divider()
        st.markdown("### ⚙️ RAG Retrieval Settings")
        st.slider(
            "Sources per query",
            1,
            20,
            min(max(s.reranker_top_k, 1), 20),
            key="top_k",
            help="Retrieved + re-ranked chunks per query",
        )
        st.toggle(
            "Hybrid Search (BM25 + Dense)", value=s.hybrid_search_enabled, key="hybrid_enabled"
        )
        st.toggle(
            "Cross-Encoder Re-ranking",
            value=s.reranker_enabled,
            key="reranker_enabled",
            help=f"Uses {s.reranker_model}. The first use downloads the model.",
        )


def _ingest_documents(uploaded_files: list, comps: Components) -> None:
    messages = []
    progress = st.progress(0.0, text="Starting ingestion…")
    for i, uf in enumerate(uploaded_files):
        name = _safe(uf.name)
        progress.progress(i / len(uploaded_files), text=f"Processing {name}…")
        try:
            _, was_dup, stats = comps.doc_service.ingest_file(uf.getvalue(), uf.name)
            if was_dup:
                messages.append(("warning", f"⏭️ {name}: already indexed"))
            else:
                saved_as = _safe(stats["source"])
                messages.append(("success", f"✅ {saved_as}: {stats['num_chunks']} chunks"))
        except DocumentError as exc:
            messages.append(("error", f"❌ {name}: {_safe(exc)}"))
    progress.empty()
    st.session_state.ingest_messages = messages


# ── Chat Tab ──────────────────────────────────────────────────────────────────
QUICK_PROMPTS = {
    "🔍 Extract Top IOCs": "Extract all IOCs (IP addresses, domain names, hashes, and CVEs) "
    "mentioned in the reports.",
    "🗺️ Map to MITRE ATT&CK": "Map the adversary techniques and procedures found in the reports "
    "to the MITRE ATT&CK matrix.",
    "📊 Executive Summary": "Provide a high-level executive threat summary detailing the main "
    "risks and attacker goals.",
    "🦠 Malware & Actors": "Identify all threat actors, threat groups, and malware families "
    "analyzed in these documents.",
}


def _render_chat_tab(comps: Components) -> None:
    if not comps.vector_store.is_ready:
        st.info(
            "No documents loaded. Upload and process threat reports in the sidebar "
            "to begin analysis.",
            icon="📤",
        )
        return

    st.markdown("#### 🤖 Threat Intelligence Assistant")

    # Quick prompt suggestion chips
    st.markdown(
        """
    <div class="cm-prompt-chips-wrapper">
        <div class="cm-prompt-chips-title">⚡ Quick Intelligence Prompts</div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    query = None
    for col, (label, prompt) in zip(
        st.columns(len(QUICK_PROMPTS)), QUICK_PROMPTS.items(), strict=True
    ):
        with col:
            if st.button(label, width="stretch"):
                query = prompt

    show_confidence = st.toggle("Show confidence & sources", value=True)

    # Messages render into this container so new ones appear above the input box
    messages = st.container()
    query = st.chat_input("Ask about threat actors, CVEs, malware, TTPs, IOCs…") or query

    with messages:
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(_answer_markdown(msg["content"]))
                if show_confidence and msg.get("result"):
                    _render_evidence(msg["result"], msg["query"])

        if query and query.strip():
            _answer(query.strip(), comps, show_confidence)


def _answer(query: str, comps: Components, show_confidence: bool) -> None:
    history = list(st.session_state.chat_history)
    st.session_state.query_history.append(query)
    st.session_state.chat_history.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(_answer_markdown(query))

    with st.chat_message("assistant"):
        placeholder = st.empty()
        placeholder.markdown("🔍 *Analyzing threat intelligence knowledge base…*")
        answer, result = "", None
        try:
            for item in comps.chat_service.chat_stream(
                query,
                history=history,
                top_k=st.session_state.top_k,
                use_hybrid=st.session_state.hybrid_enabled,
                use_reranker=st.session_state.reranker_enabled,
            ):
                if isinstance(item, str):
                    answer += item
                    placeholder.markdown(_answer_markdown(answer) + "▌")
                else:
                    result = item
        except Exception as exc:
            answer += f"\n\n⚠️ Error: {_safe(exc)}"
        placeholder.markdown(_answer_markdown(answer))
        if result and show_confidence:
            _render_evidence(result, query)

    st.session_state.chat_history.append(
        {"role": "assistant", "content": answer, "query": query, "result": result}
    )


def _render_evidence(result: RAGResult, query: str) -> None:
    """Confidence bar, supporting sources and the expanded query of one answer."""
    if not result.reranked_sources:
        return
    conf = result.confidence
    conf_color = "#12c46a" if conf >= 0.6 else "#ffd400" if conf >= 0.3 else "#ff3b30"
    st.markdown(
        f'<div class="cm-confidence-bar">'
        f'<span style="color:{conf_color}; font-size:1.1rem;">●</span> '
        f'<span class="cm-confidence-score">Confidence: {conf:.1%}</span>'
        f"</div>",
        unsafe_allow_html=True,
    )
    with st.expander(f"📄 View {len(result.reranked_sources)} supporting sources"):
        for src in result.reranked_sources:
            excerpt = src.text[:320] + ("…" if len(src.text) > 320 else "")
            st.markdown(
                f"<div class='cm-source-tag'><b>{_safe(src.source)}</b> · "
                f"Chunk {src.chunk_id} · Score: {src.score:.1%}</div>\n\n"
                f"> {_safe(' '.join(excerpt.split()))}",
                unsafe_allow_html=True,
            )
    if result.expanded_query != query:
        st.caption(f"🔍 Expanded query: {_safe(result.expanded_query)}")


# ── IOC Tab ───────────────────────────────────────────────────────────────────
def _render_ioc_tab(comps: Components) -> None:
    vs = comps.vector_store
    ioc_service = comps.ioc_service

    st.markdown("#### 🔍 Automated Indicator of Compromise (IOC) Extraction")
    col_a, col_b = st.columns([1, 1])

    with col_a:
        st.markdown("##### From All Indexed Documents")
        if vs.is_ready:
            if st.button("🔎 Extract from All Documents", key="btn_extract_all", type="primary"):
                with st.spinner("Scanning documents with NLP pattern engine…"):
                    analysis = ioc_service.analyze_chunks(vs.get_all_metadata())
                st.session_state.ioc_analysis = analysis
        else:
            st.info("Upload and process documents first.")

    with col_b:
        st.markdown("##### From Raw Text Input")
        custom_text = st.text_area(
            "Paste report text to scan for indicators",
            height=120,
            placeholder="Paste raw CTI report text, logs, or email body here…",
            key="custom_ioc_text",
        )
        st.caption(
            "Finds IPs, domains, hashes, CVEs, malware and actor names in the text. "
            "To ask a question about your reports, use the **Threat Chat** tab."
        )
        if st.button("🔎 Analyze Text", key="btn_extract_text"):
            if custom_text.strip():
                with st.spinner("Extracting indicators…"):
                    analysis = ioc_service.analyze_text(custom_text)
                if ioc_service.get_ioc_count(analysis.iocs):
                    st.session_state.ioc_analysis = analysis
                else:  # keep the earlier results and threat graph
                    st.warning(
                        "No indicators in this text. This box only scans pasted text for IPs, "
                        "domains, hashes, CVEs and similar. If you are asking a question, "
                        "type it in the **🤖 Threat Chat** tab."
                    )
            else:
                st.warning("Enter text to analyze.")

    analysis = st.session_state.ioc_analysis
    if analysis is None:
        return
    iocs = analysis.iocs
    if not iocs:
        st.info("No indicators found.")
    else:
        st.divider()

        # Summary metrics
        total = ioc_service.get_ioc_count(iocs)
        cols = st.columns(4)
        high_priority = ["IP Address", "Domain", "CVE ID", "SHA256 Hash", "Threat Actor"]
        high_count = sum(len(iocs.get(t, [])) for t in high_priority)
        with cols[0]:
            st.metric("Total Indicators", total)
        with cols[1]:
            st.metric("Categories", len(iocs))
        with cols[2]:
            st.metric("High-Priority", high_count)
        with cols[3]:
            st.metric("Threat Actors", len(iocs.get("Threat Actor", [])))

        st.divider()
        st.markdown("##### 🏷️ Category Breakdown & Indicator Tags")

        for ioc_type, values in sorted(iocs.items()):
            badge_class = (
                "cm-badge-cve"
                if "CVE" in ioc_type
                else (
                    "cm-badge-ip"
                    if "IP" in ioc_type
                    else (
                        "cm-badge-domain"
                        if "Domain" in ioc_type or "URL" in ioc_type
                        else (
                            "cm-badge-actor"
                            if "Actor" in ioc_type
                            else "cm-badge-malware" if "Malware" in ioc_type else "cm-badge"
                        )
                    )
                )
            )
            with st.expander(f"**{ioc_type}** ({len(values)} items)"):
                # Render pill tags preview
                tags_html = " ".join(
                    f'<span class="cm-badge {badge_class}">{_safe(v)}</span>' for v in values[:25]
                )
                st.markdown(tags_html, unsafe_allow_html=True)
                if len(values) > 25:
                    st.caption(
                        f"*Showing 25 of {len(values)} items above. View full list in table below:*"
                    )

                df = pd.DataFrame({"Indicator": values})
                st.dataframe(df, hide_index=True, width="stretch")

        # Download
        flat = ioc_service.to_flat_list(iocs)
        csv = pd.DataFrame(flat).to_csv(index=False).encode("utf-8-sig")  # BOM for Excel
        st.download_button(
            "⬇️ Download IOCs as CSV",
            data=csv,
            file_name="cybermind_iocs.csv",
            mime="text/csv",
            type="primary",
        )


# ── Summary Tab ───────────────────────────────────────────────────────────────
def _render_summary_tab(comps: Components) -> None:
    vs = comps.vector_store
    summary_service = comps.summary_service

    st.markdown("#### 📋 Generate Threat Intelligence Summaries & Reports")

    if not vs.is_ready:
        st.info("Upload and process documents in the sidebar to generate summaries.")
        return

    col1, col2 = st.columns([2, 1])
    with col1:
        template = st.selectbox(
            "Intelligence Report Template",
            options=summary_service.available_templates,
            format_func=lambda x: {
                "executive_brief": "📊 Executive Briefing",
                "threat_summary": "🎯 Comprehensive Threat Summary",
                "ioc_analysis": "🔍 Technical IOC Breakdown",
                "malware_analysis": "🦠 Malware Family Profile",
                "attack_mapping": "🗺️ MITRE ATT&CK Matrix Mapping",
                "incident_report": "📋 Incident Response Report",
                "detection_rule": "🛡️ Detection Rule Recommendations",
            }.get(x, x),
        )
    with col2:
        max_chunks = st.slider("Document depth (sections)", 5, 50, 20)

    if st.button("🚀 Generate AI Summary", type="primary"):
        with st.spinner("Analyzing threat reports with AI…"):
            chunks = vs.get_all_metadata()
            text, analyzed = summary_service.summarize(chunks, template, max_chunks)
        st.session_state.summary = {
            "text": text,
            "template": template,
            "coverage": f"Based on {analyzed} of {len(chunks)} indexed sections",
        }

    # Kept in the session: the download button reruns the page
    summary = st.session_state.summary
    if summary:
        st.divider()
        st.caption(summary["coverage"])
        st.markdown(_answer_markdown(summary["text"]))
        st.download_button(
            "⬇️ Download Briefing (Markdown)",
            data=summary["text"].encode(),
            file_name=f"cybermind_{summary['template']}.md",
            mime="text/markdown",
        )


# ── Analytics Tab ─────────────────────────────────────────────────────────────
def _tag_counts(chunks: list[dict[str, Any]], field: str) -> Counter[str]:
    """Number of chunks mentioning each value of a metadata field."""
    return Counter(value for chunk in chunks for value in chunk.get(field, []))


def _render_analytics_tab(comps: Components) -> None:
    vs = comps.vector_store

    st.markdown("#### 📊 Threat Intelligence Analytics Dashboard")

    if not vs.is_ready:
        st.info("Upload documents to activate analytics dashboard.")
        return

    meta_list = vs.get_all_metadata()
    sources = vs.get_sources()

    # Summary metrics
    cols = st.columns(4)
    with cols[0]:
        st.metric("📄 Indexed Docs", len(sources))
    with cols[1]:
        st.metric("🔖 Chunks Stored", vs.count)
    with cols[2]:
        st.metric("💬 Active Queries", len(st.session_state.query_history))
    with cols[3]:
        st.metric("🕸️ Graph Nodes", comps.knowledge_graph.node_count)

    st.divider()

    # Document breakdown
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("##### 📄 Chunk Distribution by Source Document")
        if sources:
            df_sources = pd.DataFrame(
                [
                    {"Document": k, "Chunks": v}
                    for k, v in sorted(sources.items(), key=lambda x: -x[1])
                ]
            )
            st.bar_chart(df_sources.set_index("Document"))

    with col2:
        st.markdown("##### 🦠 Top Malware Families Detected")
        malware_counts = _tag_counts(meta_list, "malware_families")
        if malware_counts:
            top_mal = malware_counts.most_common(10)
            df_mal = pd.DataFrame(top_mal, columns=["Malware Family", "Mentions"])
            st.bar_chart(df_mal.set_index("Malware Family"))
        else:
            st.info("No malware families detected in indexed chunks yet.")

    st.divider()
    col3, col4 = st.columns(2)

    with col3:
        st.markdown("##### 🎯 Top Threat Actors Identified")
        actor_counts = _tag_counts(meta_list, "threat_actors")
        if actor_counts:
            top_actors = actor_counts.most_common(10)
            df_actors = pd.DataFrame(top_actors, columns=["Threat Actor", "Mentions"])
            st.bar_chart(df_actors.set_index("Threat Actor"))
        else:
            st.info("No threat actors detected in indexed chunks yet.")

    with col4:
        st.markdown("##### 🔴 Most Mentioned CVEs")
        cve_counts = _tag_counts(meta_list, "cves")
        if cve_counts:
            top_cves = cve_counts.most_common(10)
            df_cves = pd.DataFrame(top_cves, columns=["CVE ID", "Mentions"])
            st.dataframe(df_cves, hide_index=True, width="stretch")
        else:
            st.info("No CVE IDs detected in indexed chunks yet.")

    # ATT&CK Techniques
    st.divider()
    st.markdown("##### 🗺️ MITRE ATT&CK Technique Coverage")
    tech_counts = _tag_counts(meta_list, "attack_techniques")
    if tech_counts:
        top_techs = tech_counts.most_common(15)
        df_techs = pd.DataFrame(top_techs, columns=["ATT&CK Technique", "Mentions"])
        st.bar_chart(df_techs.set_index("ATT&CK Technique"))
    else:
        st.info("No ATT&CK technique IDs (Txxxx) found in the indexed reports.")


# ── Threat Graph Tab ──────────────────────────────────────────────────────────
def _render_graph_tab(comps: Components) -> None:
    analysis = st.session_state.ioc_analysis

    st.markdown("#### 🕸️ Threat Intelligence Knowledge Graph")

    stats = comps.knowledge_graph.get_stats()
    cols = st.columns(3)
    with cols[0]:
        st.metric("Total Knowledge Nodes", stats["total_nodes"])
    with cols[1]:
        st.metric("Relationship Edges", stats["total_edges"])
    with cols[2]:
        st.metric("Entity Types", len(stats["node_types"]))

    if stats["node_types"]:
        st.divider()
        st.markdown("##### Entity Type Distribution")
        df_types = pd.DataFrame([{"Type": k, "Count": v} for k, v in stats["node_types"].items()])
        st.bar_chart(df_types.set_index("Type"))

    graph_data = analysis.threat_graph if analysis else {}
    nodes = graph_data.get("nodes", [])
    edges = graph_data.get("edges", [])

    if nodes:
        st.divider()
        st.markdown("##### Threat Relationship Network")
        col1, col2 = st.columns(2)
        with col1:
            st.metric("Threat Nodes", len(nodes))
        with col2:
            st.metric("Relationships", len(edges))

        st.markdown("**Entity Nodes:**")
        df_nodes = pd.DataFrame(nodes)
        if "label" in df_nodes.columns:
            st.dataframe(
                df_nodes[["type", "label"]].rename(columns={"type": "Type", "label": "Entity"}),
                hide_index=True,
                width="stretch",
            )

        if edges:
            st.markdown("**Relationships:**")
            df_edges = pd.DataFrame(edges)
            if "source" in df_edges.columns and "target" in df_edges.columns:
                st.dataframe(
                    df_edges[["source", "relation", "target"]].rename(
                        columns={"source": "From", "relation": "Relation", "target": "To"}
                    ),
                    hide_index=True,
                    width="stretch",
                )

        st.download_button(
            "⬇️ Export Graph (JSON)",
            data=json.dumps(graph_data, indent=2).encode(),
            file_name="threat_graph.json",
            mime="application/json",
            type="primary",
        )
    else:
        st.info("Run IOC extraction to build the threat graph network.")


# ── Documents Tab ─────────────────────────────────────────────────────────────
MAX_LISTED_CHUNKS = 100


def _render_docs_tab(comps: Components) -> None:
    vs = comps.vector_store

    st.markdown("#### 📁 Indexed Document Knowledge Browser")

    if not vs.is_ready:
        st.info("No threat reports indexed yet.")
        return

    sources = vs.get_sources()
    all_meta = vs.get_all_metadata()

    st.metric("Total Indexed Chunks", vs.count)
    st.markdown(f"**Indexed Files:** {', '.join(_safe(d) for d in sorted(sources))}")

    st.divider()
    search_filter = st.text_input(
        "🔍 Search chunk contents",
        placeholder="Filter by keyword (e.g., APT28, CVE-2024, cobalt strike, ransom...)",
    )

    filtered = all_meta
    needle = search_filter.strip().lower()
    if needle:
        filtered = [m for m in all_meta if needle in m.get("text", "").lower()]
        st.caption(f"{len(filtered)} matching chunks")
    if len(filtered) > MAX_LISTED_CHUNKS:
        st.caption(f"Listing the first {MAX_LISTED_CHUNKS}. Search to narrow the list.")

    docs_dict: dict[str, list] = {}
    for meta in filtered[:MAX_LISTED_CHUNKS]:
        src = meta.get("source", "unknown")
        if src not in docs_dict:
            docs_dict[src] = []
        docs_dict[src].append(meta)

    for src in sorted(docs_dict.keys()):
        chunks = docs_dict[src]
        st.markdown(f"**📄 {_safe(src)}** ({len(chunks)} chunks listed)")
        for chunk in sorted(chunks, key=lambda c: c.get("chunk_id", 0)):
            with st.expander(f"Chunk {chunk.get('chunk_id', '?')}"):
                meta_items = []
                for field in ["cves", "attack_techniques", "threat_actors", "malware_families"]:
                    values = chunk.get(field, [])
                    if values:
                        meta_items.append(
                            f"**{field.replace('_', ' ').title()}:** {_safe(', '.join(values[:5]))}"
                        )
                if meta_items:
                    st.caption(" | ".join(meta_items))
                st.text(chunk.get("text", ""))


# ── Settings Tab ──────────────────────────────────────────────────────────────
def _render_settings_tab(comps: Components) -> None:
    s = comps.settings

    st.markdown("#### ⚙️ System & Engine Configuration")
    st.info("Settings are configured via `.env` file or environment variables (`CYBERMIND_`).")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("##### 🤖 LLM Engine Settings")
        st.code(f"""
Provider:   {comps.llm.provider_name} (configured: {s.llm_provider})
Model:      {comps.llm.model_name}
Ollama URL: {s.ollama_url}
Timeout:    {s.llm_timeout}s
        """)

        st.markdown("##### 🧠 Embedding Model Settings")
        st.code(f"""
Model:     {comps.embeddings.model_name}
Dimension: {comps.embeddings.dimension}
        """)

    with col2:
        st.markdown("##### ⚡ RAG Retrieval Engine Settings")
        st.code(f"""
Vector Store:         {s.vectorstore_backend}
Hybrid Search:        {s.hybrid_search_enabled}
BM25 Weight:          {s.bm25_weight}
Dense Weight:         {s.dense_weight}
Reranker:             {s.reranker_enabled}
Reranker Model:       {s.reranker_model}
Search Top-K:         {s.search_top_k}
Reranker Top-K:       {s.reranker_top_k}
Query Expansion:      {s.query_expansion_enabled}
Context Compression:  {s.context_compression_enabled}
        """)

        st.markdown("##### ✂️ Chunking Engine Settings")
        st.code(f"""
Chunk Size:         {s.chunk_size} chars
Chunk Overlap:      {s.chunk_overlap} chars
Parent Chunk Size:  {s.parent_chunk_size} chars
        """)


# ── About Tab ─────────────────────────────────────────────────────────────────
def _render_about_tab(comps: Components) -> None:
    st.markdown("""
## 🛡️ CyberMind v2.0 — Enterprise Threat Intelligence Platform

CyberMind is a production-grade RAG and NLP threat intelligence analysis platform built for security operation centers (SOC), incident response teams, and CTI analysts.

---

### ✨ Features & Capabilities

| Feature | Description |
|---------|-------------|
| **Multi-Backend RAG** | Supports local Ollama, HuggingFace, OpenAI, Anthropic, Gemini, & OpenRouter |
| **Hybrid Vector Search** | BM25 Lexical + Dense Vector Search fused via Reciprocal Rank Fusion (RRF) |
| **Cross-Encoder Re-ranking** | Precision re-ranking of retrieved passages with a cross-encoder model |
| **Automated IOC Extraction** | Extraction of IPv4/v6, Domains, URLs, SHA256/MD5 Hashes, CVEs, and Threat Actors |
| **MITRE ATT&CK Mapping** | Automated technique extraction and adversary profiling |
| **Threat Knowledge Graph** | NetworkX-powered threat relation graph and visual entity metrics |
| **Confidence Scoring** | Per-response confidence evaluation and interactive citation expanders |

---

### 👥 Development Team

| ID | Name | Role |
|----|------|------|
| 22PC22 | Naveen R | System Architecture & RAG Pipeline |
| 22PC40 | Yuthish P | NLP Models & UI/UX Integration |

**Course:** NLP Project | **Academic Year:** 2024–25
    """)
