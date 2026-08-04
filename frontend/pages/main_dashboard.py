"""
CyberMind v2 — Main Dashboard
Enhanced Streamlit multi-tab layout with analytics, prompt chips, and cyber dark design.
"""

from __future__ import annotations

import io
import json
from pathlib import Path
from typing import Any, Dict

import pandas as pd
import streamlit as st


def render_main_dashboard(comps: Dict[str, Any]) -> None:
    _render_header(comps)
    _render_sidebar(comps)

    tab_chat, tab_ioc, tab_summary, tab_analytics, tab_graph, tab_docs, tab_settings, tab_about = st.tabs([
        "🤖 Threat Chat", "🔍 IOC Extraction", "📋 Summarize",
        "📊 Analytics", "🕸️ Threat Graph", "📁 Documents",
        "⚙️ Settings", "ℹ️ About",
    ])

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
def _render_header(comps: Dict[str, Any]) -> None:
    llm = comps.get("llm")
    vs = comps.get("vector_store")
    provider = llm.provider_name if llm else "Offline"
    model = llm.model_name if llm else "None"
    docs = vs.count if vs else 0
    sources_count = len(vs.get_sources()) if vs else 0

    st.markdown(f"""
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
                <span class="cm-live-dot"></span> 🤖 {provider} · {model}
            </span>
            <span class="cm-stat-pill">
                📦 {sources_count} docs ({docs:,} chunks)
            </span>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ── Sidebar ───────────────────────────────────────────────────────────────────
def _render_sidebar(comps: Dict[str, Any]) -> None:
    doc_service = comps["doc_service"]
    vs = comps["vector_store"]
    s = comps["settings"]

    with st.sidebar:
        st.markdown("## 📂 Threat Report Upload")
        uploaded = st.file_uploader(
            "Upload CTI Reports",
            type=["pdf", "txt", "md"],
            accept_multiple_files=True,
            help="Supports PDF, TXT, Markdown (Mandiant, CISA, CrowdStrike formats)",
        )

        col1, col2 = st.columns(2)
        with col1:
            process_btn = st.button("⚡ Process", type="primary", use_container_width=True)
        with col2:
            clear_btn = st.button("🗑️ Clear DB", use_container_width=True)

        if clear_btn:
            doc_service.clear()
            st.session_state.chat_history = []
            st.session_state.iocs_found = {}
            st.session_state.uploaded_files_list = []
            st.session_state.documents_loaded = False
            st.session_state.query_history = []
            st.success("✅ Database cleared.")
            st.rerun()

        if process_btn and uploaded:
            _ingest_documents(uploaded, doc_service, vs)

        # Status panel
        st.divider()
        st.markdown("### 📊 Engine Status")

        sources = vs.get_sources() if vs else {}
        col_a, col_b = st.columns(2)
        with col_a:
            st.metric("Documents", len(sources))
        with col_b:
            st.metric("Chunks", vs.count if vs else 0)

        llm = comps.get("llm")
        if llm:
            available = llm.is_available()
            status_icon = "🟢" if available else "🔴"
            st.caption(f"{status_icon} **Model:** {llm.provider_name} · {llm.model_name}")

        if not (vs and vs.is_ready):
            st.info("💡 Upload threat intelligence reports to activate deep RAG search.", icon="ℹ️")

        # Retrieval settings
        st.divider()
        st.markdown("### ⚙️ RAG Retrieval Settings")
        top_k = st.slider("Sources per query", 2, 10, s.reranker_top_k,
                          help="Retrieved + re-ranked chunks per query")
        st.session_state["top_k"] = top_k

        hybrid_enabled = st.toggle("Hybrid Search (BM25 + Dense)", value=s.hybrid_search_enabled)
        st.session_state["hybrid_enabled"] = hybrid_enabled

        reranker_enabled = st.toggle("Cross-Encoder Re-ranking", value=s.reranker_enabled)
        st.session_state["reranker_enabled"] = reranker_enabled


def _ingest_documents(uploaded_files, doc_service, vs) -> None:
    progress = st.sidebar.progress(0, text="Starting ingestion…")
    total = len(uploaded_files)
    new_docs = []
    duplicates = []

    for i, uf in enumerate(uploaded_files):
        progress.progress(i / total, text=f"Processing {uf.name}…")
        try:
            file_bytes = uf.read()
            n_chunks, was_dup, stats = doc_service.ingest_file(file_bytes, uf.name)
            if was_dup:
                st.sidebar.warning(f"⏭️ {uf.name}: Already indexed")
                duplicates.append(uf.name)
            else:
                new_docs.append(uf.name)
                st.sidebar.success(f"✅ {uf.name}: {stats.get('num_chunks', 0)} chunks")
        except Exception as exc:
            st.sidebar.error(f"❌ {uf.name}: {exc}")

    progress.progress(1.0, text="✅ Ingestion complete!")
    st.session_state.uploaded_files_list.extend(new_docs)
    if new_docs or duplicates:
        st.session_state.documents_loaded = True
    st.rerun()


# ── Chat Tab ──────────────────────────────────────────────────────────────────
def _render_chat_tab(comps: Dict[str, Any]) -> None:
    vs = comps["vector_store"]
    chat_service = comps["chat_service"]

    if not (vs and vs.is_ready):
        st.info("📤 No documents loaded. Upload and process threat reports in the sidebar to begin analysis.", icon="🛡️")
        return

    st.markdown("#### 🤖 Threat Intelligence Assistant")

    # Quick prompt suggestion chips
    st.markdown("""
    <div class="cm-prompt-chips-wrapper">
        <div class="cm-prompt-chips-title">⚡ Quick Intelligence Prompts</div>
    </div>
    """, unsafe_allow_html=True)

    chip_cols = st.columns(4)
    active_chip_query = None
    with chip_cols[0]:
        if st.button("🔍 Extract Top IOCs", use_container_width=True):
            active_chip_query = "Extract all IOCs (IP addresses, domain names, hashes, and CVEs) mentioned in the reports."
    with chip_cols[1]:
        if st.button("🗺️ Map to MITRE ATT&CK", use_container_width=True):
            active_chip_query = "Map the adversary techniques and procedures found in the reports to the MITRE ATT&CK matrix."
    with chip_cols[2]:
        if st.button("📊 Executive Summary", use_container_width=True):
            active_chip_query = "Provide a high-level executive threat summary detailing the main risks and attacker goals."
    with chip_cols[3]:
        if st.button("🦠 Malware & Actors", use_container_width=True):
            active_chip_query = "Identify all threat actors, threat groups, and malware families analyzed in these documents."

    show_confidence = st.toggle("Show confidence & sources", value=True)

    # Render Chat History
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if show_confidence and msg.get("confidence") is not None:
                conf = msg["confidence"]
                conf_color = "#10b981" if conf >= 0.6 else "#f59e0b" if conf >= 0.3 else "#f43f5e"
                st.markdown(
                    f'<div class="cm-confidence-bar">'
                    f'<span style="color:{conf_color}; font-size:1.1rem;">●</span> '
                    f'<span class="cm-confidence-score">Confidence: {conf:.1%}</span>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
            if show_confidence and msg.get("sources"):
                with st.expander(f"📄 View {len(msg['sources'])} supporting sources"):
                    for s in msg["sources"]:
                        st.markdown(
                            f"<div class='cm-source-tag'><b>{s['source']}</b> · Chunk {s['chunk_id']} · Score: {s.get('score', 0):.1%}</div>\n\n"
                            f"> {s['text'][:320]}…",
                            unsafe_allow_html=True
                        )
            if msg.get("expanded_query") and msg["expanded_query"] != msg.get("query", ""):
                st.caption(f"🔍 Expanded: `{msg['expanded_query']}`")

    # Handle input
    input_query = st.chat_input("Ask about threat actors, CVEs, malware, TTPs, IOCs…")
    query = active_chip_query or input_query

    if not query:
        return

    # Track query history
    st.session_state.query_history.append(query)
    st.session_state.chat_history.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    top_k = st.session_state.get("top_k", 5)

    with st.chat_message("assistant"):
        placeholder = st.empty()
        full_answer = ""
        final_result = None

        placeholder.markdown("🔍 *Analyzing threat intelligence knowledge base…*")
        try:
            gen = chat_service.chat_stream(
                query=query,
                history=st.session_state.chat_history[:-1],
                top_k=top_k,
            )
            for item in gen:
                if isinstance(item, str):
                    full_answer += item
                    placeholder.markdown(full_answer + "▌")
                else:
                    final_result = item
            if full_answer:
                placeholder.markdown(full_answer)
            else:
                full_answer = (
                    "⚠️ **LLM Response Timeout or Error**: The configured LLM provider did not return a response "
                    "in time. If using local Ollama on CPU, it may be timing out. You can switch to Gemini or OpenRouter "
                    "in `.env` for fast cloud responses."
                )
                placeholder.markdown(full_answer)
        except Exception as exc:
            placeholder.markdown(f"⚠️ Error: {exc}")
            full_answer = f"Error: {exc}"

        if final_result and show_confidence:
            conf = final_result.confidence
            conf_color = "#10b981" if conf >= 0.6 else "#f59e0b" if conf >= 0.3 else "#f43f5e"
            st.markdown(
                f'<div class="cm-confidence-bar">'
                f'<span style="color:{conf_color}; font-size:1.1rem;">●</span> '
                f'<span class="cm-confidence-score">Confidence: {conf:.1%}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
            if final_result.reranked_sources:
                with st.expander(f"📄 View {len(final_result.reranked_sources)} supporting sources"):
                    for src in final_result.reranked_sources:
                        st.markdown(
                            f"<div class='cm-source-tag'><b>{src.source}</b> · Chunk {src.chunk_id} · Score: {src.score:.1%}</div>\n\n"
                            f"> {src.text[:320]}…",
                            unsafe_allow_html=True
                        )
            if final_result.expanded_query != query:
                st.caption(f"🔍 Expanded query: `{final_result.expanded_query}`")

    # Store in history
    msg: Dict[str, Any] = {
        "role": "assistant",
        "content": full_answer,
        "query": query,
    }
    if final_result:
        msg["confidence"] = final_result.confidence
        msg["sources"] = [
            {"source": s.source, "chunk_id": s.chunk_id, "score": s.score, "text": s.text[:300]}
            for s in final_result.reranked_sources
        ]
        msg["expanded_query"] = final_result.expanded_query

    st.session_state.chat_history.append(msg)


# ── IOC Tab ───────────────────────────────────────────────────────────────────
def _render_ioc_tab(comps: Dict[str, Any]) -> None:
    vs = comps["vector_store"]
    ioc_service = comps["ioc_service"]

    st.markdown("#### 🔍 Automated Indicator of Compromise (IOC) Extraction")
    col_a, col_b = st.columns([1, 1])

    with col_a:
        st.markdown("##### From All Indexed Documents")
        if vs and vs.is_ready:
            if st.button("🔎 Extract from All Documents", key="btn_extract_all", type="primary"):
                with st.spinner("Scanning documents with NLP pattern engine…"):
                    iocs = ioc_service.extract_from_chunks(vs.get_all_metadata())
                    st.session_state.iocs_found = iocs
                    if iocs:
                        total = ioc_service.get_ioc_count(iocs)
                        st.success(f"Found {total:,} threat indicators across {len(iocs)} categories!")
                    else:
                        st.info("No indicators found.")
        else:
            st.info("Upload and process documents first.")

    with col_b:
        st.markdown("##### From Raw Text Input")
        custom_text = st.text_area(
            "Paste threat report snippet",
            height=120,
            placeholder="Paste raw CTI report text, logs, or email body here…",
            key="custom_ioc_text",
        )
        if st.button("🔎 Analyze Text", key="btn_extract_text"):
            if custom_text.strip():
                with st.spinner("Extracting indicators…"):
                    iocs = ioc_service.extract_from_text(custom_text)
                    st.session_state.iocs_found = iocs
                    if iocs:
                        total = ioc_service.get_ioc_count(iocs)
                        st.success(f"Found {total:,} indicators!")
                    else:
                        st.info("No indicators found.")
            else:
                st.warning("Enter text to analyze.")

    iocs = st.session_state.iocs_found
    if isinstance(iocs, dict) and iocs:
        st.divider()

        # Summary metrics
        total = ioc_service.get_ioc_count(iocs)
        cols = st.columns(4)
        high_priority = ["IP Address", "Domain", "CVE ID", "SHA256 Hash", "Threat Actor"]
        high_count = sum(len(iocs.get(t, [])) for t in high_priority)
        with cols[0]: st.metric("Total Indicators", total)
        with cols[1]: st.metric("Categories", len(iocs))
        with cols[2]: st.metric("High-Priority", high_count)
        with cols[3]: st.metric("Threat Actors", len(iocs.get("Threat Actor", [])))

        st.divider()
        st.markdown("##### 🏷️ Category Breakdown & Indicator Tags")

        for ioc_type, values in sorted(iocs.items()):
            badge_class = (
                "cm-badge-cve" if "CVE" in ioc_type
                else "cm-badge-ip" if "IP" in ioc_type
                else "cm-badge-domain" if "Domain" in ioc_type or "URL" in ioc_type
                else "cm-badge-actor" if "Actor" in ioc_type
                else "cm-badge-malware" if "Malware" in ioc_type
                else "cm-badge"
            )
            with st.expander(f"**{ioc_type}** ({len(values)} items)"):
                # Render pill tags preview
                tags_html = " ".join(f'<span class="cm-badge {badge_class}">{v}</span>' for v in values[:25])
                st.markdown(tags_html, unsafe_allow_html=True)
                if len(values) > 25:
                    st.caption(f"*Showing 25 of {len(values)} items above. View full list in table below:*")

                df = pd.DataFrame({"Indicator": values})
                st.dataframe(df, hide_index=True, use_container_width=True)

        # Download
        flat = ioc_service.to_flat_list(iocs)
        csv = pd.DataFrame(flat).to_csv(index=False).encode()
        st.download_button("⬇️ Download IOCs as CSV", data=csv,
                           file_name="cybermind_iocs.csv", mime="text/csv", type="primary")


# ── Summary Tab ───────────────────────────────────────────────────────────────
def _render_summary_tab(comps: Dict[str, Any]) -> None:
    vs = comps["vector_store"]
    summary_service = comps["summary_service"]

    st.markdown("#### 📋 Generate Threat Intelligence Summaries & Reports")

    if not (vs and vs.is_ready):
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
            summary = summary_service.summarize_with_template(chunks, template, max_chunks)
        st.divider()
        st.markdown(summary)
        st.download_button(
            "⬇️ Download Briefing (Markdown)",
            data=summary.encode(),
            file_name=f"cybermind_{template}.md",
            mime="text/markdown",
        )


# ── Analytics Tab ─────────────────────────────────────────────────────────────
def _render_analytics_tab(comps: Dict[str, Any]) -> None:
    vs = comps["vector_store"]

    st.markdown("#### 📊 Threat Intelligence Analytics Dashboard")

    if not (vs and vs.is_ready):
        st.info("Upload documents to activate analytics dashboard.")
        return

    meta_list = vs.get_all_metadata()
    sources = vs.get_sources()

    # Summary metrics
    cols = st.columns(4)
    with cols[0]: st.metric("📄 Indexed Docs", len(sources))
    with cols[1]: st.metric("🔖 Chunks Stored", vs.count)
    with cols[2]: st.metric("💬 Active Queries", len(st.session_state.query_history))
    with cols[3]:
        kg = comps.get("knowledge_graph")
        st.metric("🕸️ Graph Nodes", kg.node_count if kg else 0)

    st.divider()

    # Document breakdown
    col1, col2 = st.columns(2)

    with col1:
        st.markdown("##### 📄 Chunk Distribution by Source Document")
        if sources:
            df_sources = pd.DataFrame(
                [{"Document": k, "Chunks": v} for k, v in sorted(sources.items(), key=lambda x: -x[1])]
            )
            st.bar_chart(df_sources.set_index("Document"))

    with col2:
        st.markdown("##### 🦠 Top Malware Families Detected")
        malware_counts: Dict[str, int] = {}
        for meta in meta_list:
            for mal in meta.get("malware_families", []):
                malware_counts[mal] = malware_counts.get(mal, 0) + 1
        if malware_counts:
            top_mal = sorted(malware_counts.items(), key=lambda x: -x[1])[:10]
            df_mal = pd.DataFrame(top_mal, columns=["Malware Family", "Mentions"])
            st.bar_chart(df_mal.set_index("Malware Family"))
        else:
            st.info("No malware families detected in indexed chunks yet.")

    st.divider()
    col3, col4 = st.columns(2)

    with col3:
        st.markdown("##### 🎯 Top Threat Actors Identified")
        actor_counts: Dict[str, int] = {}
        for meta in meta_list:
            for actor in meta.get("threat_actors", []):
                actor_counts[actor] = actor_counts.get(actor, 0) + 1
        if actor_counts:
            top_actors = sorted(actor_counts.items(), key=lambda x: -x[1])[:10]
            df_actors = pd.DataFrame(top_actors, columns=["Threat Actor", "Mentions"])
            st.bar_chart(df_actors.set_index("Threat Actor"))
        else:
            st.info("No threat actors detected in indexed chunks yet.")

    with col4:
        st.markdown("##### 🔴 Top Critical CVEs")
        cve_counts: Dict[str, int] = {}
        for meta in meta_list:
            for cve in meta.get("cves", []):
                cve_counts[cve] = cve_counts.get(cve, 0) + 1
        if cve_counts:
            top_cves = sorted(cve_counts.items(), key=lambda x: -x[1])[:10]
            df_cves = pd.DataFrame(top_cves, columns=["CVE ID", "Mentions"])
            st.dataframe(df_cves, hide_index=True, use_container_width=True)
        else:
            st.info("No CVE IDs detected in indexed chunks yet.")

    # ATT&CK Techniques
    st.divider()
    st.markdown("##### 🗺️ MITRE ATT&CK Technique Coverage")
    tech_counts: Dict[str, int] = {}
    for meta in meta_list:
        for tech in meta.get("attack_techniques", []):
            tech_counts[tech] = tech_counts.get(tech, 0) + 1
    if tech_counts:
        top_techs = sorted(tech_counts.items(), key=lambda x: -x[1])[:15]
        df_techs = pd.DataFrame(top_techs, columns=["ATT&CK Technique", "Mentions"])
        st.bar_chart(df_techs.set_index("ATT&CK Technique"))
    else:
        st.info("No ATT&CK techniques detected yet. Run IOC extraction to populate this view.")


# ── Threat Graph Tab ──────────────────────────────────────────────────────────
def _render_graph_tab(comps: Dict[str, Any]) -> None:
    ioc_service = comps["ioc_service"]
    kg = comps.get("knowledge_graph")

    st.markdown("#### 🕸️ Threat Intelligence Knowledge Graph")

    if kg:
        stats = kg.get_stats()
        if stats:
            cols = st.columns(3)
            with cols[0]: st.metric("Total Knowledge Nodes", stats.get("total_nodes", 0))
            with cols[1]: st.metric("Relationship Edges", stats.get("total_edges", 0))
            with cols[2]:
                node_types = stats.get("node_types", {})
                st.metric("Entity Types", len(node_types))

            if node_types:
                st.divider()
                st.markdown("##### Entity Type Distribution")
                df_types = pd.DataFrame(
                    [{"Type": k, "Count": v} for k, v in node_types.items()]
                )
                st.bar_chart(df_types.set_index("Type"))

    graph_data = ioc_service.get_threat_graph()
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
            st.dataframe(df_nodes[["type", "label"]].rename(columns={"type": "Type", "label": "Entity"}),
                         hide_index=True, use_container_width=True)

        if edges:
            st.markdown("**Relationships:**")
            df_edges = pd.DataFrame(edges)
            if "source" in df_edges.columns and "target" in df_edges.columns:
                st.dataframe(
                    df_edges[["source", "relation", "target"]].rename(
                        columns={"source": "From", "relation": "Relation", "target": "To"}
                    ),
                    hide_index=True, use_container_width=True,
                )

        st.download_button(
            "⬇️ Export Graph (JSON)",
            data=json.dumps(graph_data, indent=2).encode(),
            file_name="threat_graph.json",
            mime="application/json",
            type="primary"
        )
    else:
        st.info("Run IOC extraction to build the threat graph network.")


# ── Documents Tab ─────────────────────────────────────────────────────────────
def _render_docs_tab(comps: Dict[str, Any]) -> None:
    vs = comps["vector_store"]

    st.markdown("#### 📁 Indexed Document Knowledge Browser")

    if not (vs and vs.is_ready):
        st.info("No threat reports indexed yet.")
        return

    sources = vs.get_sources()
    all_meta = vs.get_all_metadata()

    st.metric("Total Indexed Chunks", vs.count)
    st.markdown(f"**Indexed Files:** {', '.join(f'`{d}`' for d in sorted(sources.keys()))}")

    st.divider()
    search_filter = st.text_input("🔍 Search chunk contents", placeholder="Filter by keyword (e.g., APT28, CVE-2024, cobalt strike, ransom...)")

    filtered = all_meta
    if search_filter.strip():
        filtered = [m for m in all_meta if search_filter.lower() in m.get("text", "").lower()]
        st.caption(f"Showing {len(filtered)} matching chunks")

    docs_dict: Dict[str, list] = {}
    for meta in filtered[:100]:
        src = meta.get("source", "unknown")
        if src not in docs_dict:
            docs_dict[src] = []
        docs_dict[src].append(meta)

    for src in sorted(docs_dict.keys()):
        chunks = docs_dict[src]
        st.markdown(f"**📄 {src}** ({len(chunks)} chunks listed)")
        for chunk in sorted(chunks, key=lambda c: c.get("chunk_id", 0)):
            with st.expander(f"Chunk {chunk.get('chunk_id', '?')}"):
                meta_items = []
                for field in ["cves", "attack_techniques", "threat_actors", "malware_families"]:
                    values = chunk.get(field, [])
                    if values:
                        meta_items.append(f"**{field.replace('_', ' ').title()}:** {', '.join(values[:5])}")
                if meta_items:
                    st.caption(" | ".join(meta_items))
                st.markdown(chunk.get("text", ""))


# ── Settings Tab ──────────────────────────────────────────────────────────────
def _render_settings_tab(comps: Dict[str, Any]) -> None:
    s = comps["settings"]

    st.markdown("#### ⚙️ System & Engine Configuration")
    st.info("Settings are configured via `.env` file or environment variables (`CYBERMIND_`).")

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("##### 🤖 LLM Engine Settings")
        st.code(f"""
Provider:   {s.llm_provider}
Model:      {s.llm_model}
Ollama URL: {s.ollama_url}
Timeout:    {s.llm_timeout}s
        """)

        st.markdown("##### 🧠 Embedding Model Settings")
        st.code(f"""
Model:     {s.embedding_model}
Dimension: {s.embedding_dimension}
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
def _render_about_tab(comps: Dict[str, Any]) -> None:
    st.markdown("""
## 🛡️ CyberMind v2.0 — Enterprise Threat Intelligence Platform

CyberMind is a production-grade RAG and NLP threat intelligence analysis platform built for security operation centers (SOC), incident response teams, and CTI analysts.

---

### ✨ Features & Capabilities

| Feature | Description |
|---------|-------------|
| **Multi-Backend RAG** | Supports local Ollama, HuggingFace, OpenAI, Anthropic, Gemini, & OpenRouter |
| **Hybrid Vector Search** | BM25 Lexical + Dense Vector Search fused via Reciprocal Rank Fusion (RRF) |
| **Cross-Encoder Re-ranking** | Precision re-ranking using BAAI/bge-reranker models |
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
