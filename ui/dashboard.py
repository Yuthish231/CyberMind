"""
CyberMind Dashboard
Main Streamlit UI layout with sidebar, tabs, and all interactive panels.
"""

import streamlit as st
import pandas as pd
from pathlib import Path


def render_dashboard():
    # ── Header ─────────────────────────────────────────────────────────────────
    st.markdown("""
    <div class="cm-header">
        <span class="cm-logo">▲</span>
        <div>
            <h1 class="cm-title">CyberMind</h1>
            <p class="cm-subtitle">Threat Intelligence Analysis Platform</p>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Sidebar ────────────────────────────────────────────────────────────────
    _render_sidebar()

    # ── Main Tabs ──────────────────────────────────────────────────────────────
    tab_chat, tab_ioc, tab_summary, tab_docs, tab_about = st.tabs([
        "Chat", "IOC Extraction", "Summarize", "Documents", "About"
    ])

    with tab_chat:
        _render_chat_tab()

    with tab_ioc:
        _render_ioc_tab()

    with tab_summary:
        _render_summary_tab()

    with tab_docs:
        _render_docs_tab()

    with tab_about:
        _render_about_tab()


# ── Sidebar ────────────────────────────────────────────────────────────────────

def _render_sidebar():
    with st.sidebar:
        st.markdown("## Document Upload")

        uploaded = st.file_uploader(
            "Upload threat reports",
            type=["pdf", "txt", "md"],
            accept_multiple_files=True,
            help="Supports PDF and text formats (Mandiant, CISA, CrowdStrike, etc.)",
        )

        col1, col2 = st.columns(2)
        with col1:
            ingest_btn = st.button("Process")
        with col2:
            clear_btn = st.button("Clear")

        if clear_btn:
            st.session_state.vector_store.clear()
            st.session_state.documents_loaded  = False
            st.session_state.chat_history      = []
            st.session_state.iocs_found        = {}
            st.session_state.uploaded_files_list = []
            st.success("Database cleared successfully.")
            st.rerun()

        if ingest_btn and uploaded:
            _ingest_documents(uploaded)

        # ── Status panel ───────────────────────────────────────────────────────
        st.divider()
        st.markdown("### System Status")

        vs    = st.session_state.vector_store
        ready = vs.is_ready if vs else False

        col_status = st.columns(2)
        with col_status[0]:
            st.metric("Documents", len(st.session_state.uploaded_files_list))
        with col_status[1]:
            st.metric("Chunks Indexed", vs.total_chunks if vs else 0)

        provider = st.session_state.llm_handler.provider if st.session_state.llm_handler else "fallback"
        provider_display = provider.replace("_", " ").title()
        st.caption(f"Analysis Engine: {provider_display}")

        if not ready:
            with st.info(icon=None):
                st.write("Upload documents to begin analysis.")

        st.divider()
        st.markdown("### Retrieval Settings")
        top_k = st.slider("Number of sources", 2, 10, 5,
                           help="Retrieve this many document chunks per query")
        st.session_state["top_k"] = top_k



# ── Ingest logic ───────────────────────────────────────────────────────────────

def _ingest_documents(uploaded_files):
    dp = st.session_state.doc_processor
    vs = st.session_state.vector_store
    print(f"[INGEST] Starting ingestion of {len(uploaded_files)} files")

    progress = st.sidebar.progress(0, text="Starting ingestion…")
    total    = len(uploaded_files)
    names    = []
    duplicates = []

    for i, uf in enumerate(uploaded_files):
        print(f"[INGEST] [{i+1}/{total}] Processing file: {uf.name}")
        progress.progress((i) / total, text=f"Processing {uf.name}…")
        try:
            file_bytes = uf.read()
            print(f"[INGEST] File size: {len(file_bytes)} bytes")
            chunks     = dp.process_file(file_bytes, uf.name)
            print(f"[INGEST] Processed into {len(chunks)} chunks")
            total_chunks, was_duplicate = vs.add_chunks(chunks)
            print(f"[INGEST] Vector store now has {total_chunks} total chunks, duplicate={was_duplicate}")
            
            stats = dp.get_stats(chunks)
            
            if was_duplicate:
                # Document already indexed, skip it
                st.sidebar.warning(
                    f"⏭️ {uf.name}: Already indexed (skipped duplicate)"
                )
                duplicates.append(uf.name)
            else:
                # New document, successfully indexed
                names.append(uf.name)
                st.sidebar.success(
                    f"✅ {uf.name}: {stats['num_chunks']} chunks added"
                )
        except Exception as exc:
            st.sidebar.error(f"❌ {uf.name}: {exc}")

    progress.progress(1.0, text="Ingestion complete!")
    
    # Update session state only with new documents
    st.session_state.uploaded_files_list.extend(names)
    if names or duplicates:
        st.session_state.documents_loaded = True
    
    st.rerun()


# ── Chat Tab ───────────────────────────────────────────────────────────────────

def _render_chat_tab():
    vs  = st.session_state.vector_store
    llm = st.session_state.llm_handler

    if not (vs and vs.is_ready):
        st.info("No documents loaded. Upload and process threat reports to begin analysis.", icon=None)
        return

    st.markdown("#### Ask questions about your threat intelligence documents")

    # Chat history display
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("sources"):
                with st.expander("View sources"):
                    for s in msg["sources"]:
                        st.markdown(
                            f"**{s['source']}** (Chunk {s['chunk_id']}) — Relevance: {s.get('score', 0):.1%}\n\n{s['text'][:300]}…"
                        )

    # Input
    query = st.chat_input("Ask about threat actors, tactics, vulnerabilities, IOCs...")
    if not query:
        return

    # Add user message
    st.session_state.chat_history.append({"role": "user", "content": query})
    with st.chat_message("user"):
        st.markdown(query)

    # Retrieve + generate
    top_k  = st.session_state.get("top_k", 5)
    chunks = vs.search(query, top_k=top_k)

    with st.chat_message("assistant"):
        placeholder = st.empty()
        full_answer = ""
        ollama_failed = False

        # ── ATTEMPT 1: Ollama LLM (streaming) ──
        try:
            placeholder.markdown("Analyzing with AI assistant...")
            
            for token in llm.stream(query, chunks, st.session_state.chat_history[:-1]):
                if token:
                    full_answer += token
                    placeholder.markdown(full_answer + "▌")
            
            if full_answer.strip():
                placeholder.markdown(full_answer)
            else:
                print("[Chat] Ollama stream returned empty")
                ollama_failed = True
                
        except Exception as exc:
            print(f"[Chat] Ollama streaming failed: {exc}")
            ollama_failed = True
        
        # ── ATTEMPT 2: Fallback to AI (HuggingFace or alternative) ──
        if ollama_failed or not full_answer.strip():
            try:
                placeholder.markdown("Using alternative AI model...")
                full_answer = llm.query(query, chunks, st.session_state.chat_history[:-1])
                
                if full_answer.strip():
                    placeholder.markdown(full_answer)
                else:
                    print("[Chat] AI model returned empty, falling back to document matching")
                    full_answer = None
                    
            except Exception as exc:
                print(f"[Chat] AI fallback failed: {exc}")
                full_answer = None
        
        # ── ATTEMPT 3: Last resort - Document matching ──
        if not full_answer or not full_answer.strip():
            placeholder.markdown("Extracting relevant information from documents...")
            # If we still have no answer, it means the query handler's cleanup worked
            # but returned empty - show what we found in document matching
            if chunks:
                doc_results = []
                for i, chunk in enumerate(chunks, 1):
                    src = chunk.get("source", "unknown")
                    cid = chunk.get("chunk_id", i)
                    score = chunk.get("score", 0)
                    text_preview = chunk.get("text", "")[:300]
                    doc_results.append(
                        f"**[Result {i}]** {src} (Section {cid}) — Relevance: {score:.1%}\n\n{text_preview}…"
                    )
                
                if doc_results:
                    full_answer = "\n\n---\n\n".join(doc_results)
                    placeholder.markdown(full_answer)
                else:
                    full_answer = "Unable to find relevant information with any analysis method. Please try rephrasing your question."
                    placeholder.markdown(full_answer)
            else:
                full_answer = "No relevant documents found. Please upload threat reports and try again."
                placeholder.markdown(full_answer)

        # Source information
        if chunks:
            with st.expander("View source documents"):
                for chunk in chunks:
                    st.markdown(
                        f"**{chunk['source']}** (Section {chunk['chunk_id']}) — Score: {chunk.get('score',0):.1%}\n\n{chunk['text'][:300]}…"
                    )

    st.session_state.chat_history.append({
        "role":    "assistant",
        "content": full_answer,
        "sources": chunks,
    })


# ── IOC Tab ────────────────────────────────────────────────────────────────────

def _render_ioc_tab():
    ner = st.session_state.ner_extractor
    vs  = st.session_state.vector_store

    st.markdown("#### Extract threat indicators from your documents")

    col_a, col_b = st.columns([1, 1])

    with col_a:
        st.markdown("##### From All Documents")
        if vs and vs.is_ready:
            extract_all = st.button("Extract from All Documents", key="extract_all_btn")
            if extract_all:
                with st.spinner("Analyzing all documents..."):
                    try:
                        iocs = ner.extract_from_chunks(vs._metadata)
                        
                        if not iocs:
                            st.info("No threat indicators found in the analyzed documents.", icon=None)
                        else:
                            st.session_state.iocs_found = iocs
                            total = sum(len(v) for v in iocs.values())
                            st.success(f"Found {total} threat indicators across {len(iocs)} categories")
                    except Exception as e:
                        st.error(f"Error extracting indicators: {str(e)}")
        else:
            st.info("Upload and process documents first to extract indicators.", icon=None)

    with col_b:
        st.markdown("##### From Custom Text")
        custom_text = st.text_area(
            "Threat report or intelligence text",
            height=120,
            placeholder="Paste threat intelligence text here...",
            label_visibility="collapsed",
            key="custom_ioc_text"
        )
        
        extract_text = st.button("Analyze Text", key="extract_text_btn")
        if extract_text:
            if custom_text.strip():
                with st.spinner("Analyzing threat text..."):
                    try:
                        iocs = ner.extract(custom_text)
                        
                        if not iocs:
                            st.info("No threat indicators found in the provided text.", icon=None)
                        else:
                            st.session_state.iocs_found = iocs
                            total = sum(len(v) for v in iocs.values())
                            st.success(f"Found {total} threat indicators across {len(iocs)} categories")
                    except Exception as e:
                        st.error(f"Error analyzing text: {str(e)}")
            else:
                st.error("Please enter text to analyze.")

    # Display results
    iocs = st.session_state.iocs_found
    
    if isinstance(iocs, dict) and iocs:
        st.divider()
        st.markdown("#### Indicators Found")
        
        # Summary metrics
        total = sum(len(v) for v in iocs.values())
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Indicators", total)
        with col2:
            st.metric("Categories", len(iocs))
        with col3:
            st.metric("Indicator Types", len(iocs))

        st.divider()
        
        # Detailed view by category
        for ioc_type, values in sorted(iocs.items()):
            with st.expander(f"{ioc_type} ({len(values)})"):
                df = pd.DataFrame({"Indicator": values})
                st.dataframe(df, hide_index=True)

        # Download option
        flat   = ner.to_flat_list(iocs)
        df_all = pd.DataFrame(flat)
        csv    = df_all.to_csv(index=False).encode()
        st.download_button(
            "Download as CSV",
            data=csv,
            file_name="threat_indicators.csv",
            mime="text/csv"
        )
    


# ── Summary Tab ────────────────────────────────────────────────────────────────

def _render_summary_tab():
    vs   = st.session_state.vector_store
    summ = st.session_state.summarizer

    st.markdown("#### Generate executive summary from documents")

    if not (vs and vs.is_ready):
        st.info("Upload and process documents first to create a summary.", icon=None)
        return

    max_chunks = st.slider("Number of document sections to analyze", 5, 50, 20,
                            help="Higher values = more comprehensive analysis (takes longer)")

    gen_summary = st.button("Generate Summary")
    if gen_summary:
        with st.spinner("Analyzing documents..."):
            summary = summ.summarize(vs._metadata, max_chunks=max_chunks)

        st.divider()
        st.markdown(summary)

        st.download_button(
            "Download Summary",
            data=summary.encode(),
            file_name="threat_intelligence_summary.md",
            mime="text/markdown"
        )


# ── Documents Tab ──────────────────────────────────────────────────────────────

def _render_docs_tab():
    vs = st.session_state.vector_store

    st.markdown("#### Browse indexed documents")

    if not (vs and vs.is_ready):
        st.info("No documents indexed yet.", icon=None)
        return

    files = st.session_state.uploaded_files_list
    st.markdown(f"**Loaded documents:** {', '.join(f'`{f}`' for f in files)}")
    st.metric("Total indexed sections", vs.total_chunks)

    st.divider()
    
    search_filter = st.text_input("Search by keyword")

    chunks = vs._metadata
    if search_filter:
        chunks = [c for c in chunks if search_filter.lower() in c["text"].lower()]

    st.caption(f"Showing {min(len(chunks), 50)} of {len(chunks)} sections")

    # Group chunks by source document
    docs_dict = {}
    for chunk in chunks[:50]:
        source = chunk['source']
        if source not in docs_dict:
            docs_dict[source] = []
        docs_dict[source].append(chunk)
    
    # Display all sections from each document
    for source in sorted(docs_dict.keys()):
        st.markdown(f"**{source}**")
        for chunk in sorted(docs_dict[source], key=lambda c: c['chunk_id']):
            with st.expander(f"Section {chunk['chunk_id']}"):
                st.markdown(chunk["text"])


# ── About Tab ──────────────────────────────────────────────────────────────────

def _render_about_tab():
    st.markdown("""
## CyberMind: Threat Intelligence Analysis Platform

CyberMind is an intelligent Retrieval-Augmented Generation (RAG) system designed for security analysts, 
incident responders, and threat intelligence teams. Upload threat reports, ask natural language questions, 
extract indicators of compromise, and generate executive briefs — powered by FREE local AI models.

---

### What This System Does

CyberMind combines semantic document search with large language models to help security teams:

1. **Search** threat intelligence documents by meaning, not just keywords
2. **Answer** natural language questions with full source attribution
3. **Extract** Indicators of Compromise (IOCs) automatically
4. **Summarize** long reports into actionable briefs
5. **Manage** large document collections with powerful search

### Best Use Cases

- **Incident Response**: Quickly search breach reports and correlate findings
- **Threat Analysis**: Extract IOCs and tactics automatically from reports
- **SOC Operations**: Analyze threat reports without context switching
- **Security Research**: Find patterns and connections across multiple reports
- **Threat Intelligence**: Generate summaries and briefs in seconds

---

### How It Works

**Document Processing**
- Upload PDF, TXT, or Markdown threat reports
- Automatically cleaned, validated, and split into overlapping sections
- Fully local processing — no data sent elsewhere

**Intelligent Indexing**
- Each document section converted to semantic embeddings
- Indexed using FAISS for instant similarity search
- Completely offline, no cloud dependencies

**Knowledge Retrieval**
- Your questions converted to embeddings
- Semantic search finds most relevant document sections
- Source attribution provided for every result

**Answer Generation**
- Retrieved context + your question → local language model
- Generates accurate, grounded answers with citations
- Operates with Ollama Mistral 7B or Hugging Face FLAN-T5
- Zero API costs, completely free

**Threat Indicator Extraction**
- Detects IP addresses, domains, URLs, email addresses
- Finds CVE identifiers, file hashes (MD5/SHA1/SHA256)
- Identifies threat actors and malware names
- Extracts named entities (organization, person, location)
- Export results as CSV for SIEM integration

---

### Key Features

| Feature | Capability |
|---------|-----------|
| **Intelligence Chat** | Ask questions with full source citations |
| **IOC Extraction** | Extract 15+ indicator types automatically |
| **Report Summarization** | Generate executive summaries instantly |
| **Document Search** | Browse and search indexed sections |
| **Data Export** | CSV and Markdown exports |
| **Offline Operation** | Works 100% offline with local models |
| **Zero Cost** | Completely free, no API charges |
| **Privacy First** | All data stays on your machine |

---

### AI Models

**Primary Model**: Ollama Mistral 7B (Local)
- Open source, free, runs locally
- Strong reasoning capabilities for threat analysis
- Requires: 4GB GPU memory or 8GB RAM minimum

**Fallback Model**: Hugging Face FLAN-T5 (Local)
- Automatic download on first use
- Works on CPU with lower performance
- 250M parameters, minimal memory requirements

**No external APIs** — no OpenAI, Claude, or similar services.

---

### Supported Indicators

IP Addresses • Domain Names • URLs • Email Addresses • File Hashes (MD5/SHA1/SHA256) • CVE IDs • 
MITRE ATT&CK Techniques • Registry Keys • File Paths • Threat Actor Names • Malware Names • 
Named Entities (Organization, Person, Location)

---

### Development Team

| ID | Name |
|---|---|
| 22PC22 | Naveen R |
| 22PC40 | Yuthish P |

**Course**: NLP Mini-Project  
**Academic Year**: 2024–25

---

### Technology Stack

| Component | Technology |
|-----------|-----------|
| **User Interface** | Streamlit |
| **Embeddings** | sentence-transformers (all-MiniLM-L6-v2) |
| **Vector Search** | FAISS |
| **Language Model** | Ollama (Mistral 7B) or Transformers |
| **NLP Processing** | spaCy + custom pattern matching |
| **Document Parsing** | pdfplumber, PyMuPDF |
| **Data Processing** | pandas, numpy |
| **Export Formats** | CSV, Markdown |

---

### Architecture

```
Threat Reports → Document Processing → Section Chunking
        ↓
    Vector Embeddings (sentence-transformers)
        ↓
    FAISS Index (Local Vector Database)
        ↓
   User Question → Embedding → Semantic Search
        ↓
  Retrieved Sections + Local LLM → Grounded Answer
        ↓
  Results with Source Attribution
```

---

### Privacy and Cost

- **100% Offline**: Works without internet connection
- **Zero Cost**: No subscription, no API charges
- **Private**: Your data never leaves your computer
- **Auditable**: All code available for review

---

### Getting Started

For setup instructions and quick start guides, see the project README.
""")

