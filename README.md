# 🛡️ CyberMind v2 — RAG-Powered Threat Intelligence Platform

> **22PC22 Naveen R · 22PC40 Yuthish P**  
> NLP Project | 2024–25

---

## 📌 Overview

**CyberMind v2** is an enterprise-grade Retrieval-Augmented Generation (RAG) platform designed for cybersecurity analysts. It processes unstructured CTI (Cyber Threat Intelligence) reports—PDFs, text files, advisories—to enable fast, grounded natural language Q&A, automated Indicator of Compromise (IOC) extraction, MITRE ATT&CK technique mapping, and executive threat summarization.

---

## ✨ Key Features

- **🤖 Multi-Provider LLM Architecture**:
  - **Google Gemini**: Supports `gemini-1.5-flash` (1,500 free requests/day) and `gemini-2.5-pro` via official `google-genai` SDK.
  - **OpenRouter**: Free access to `meta-llama/llama-3.3-70b-instruct:free` and `deepseek/deepseek-r1:free`.
  - **Ollama**: 100% offline, local inference via `mistral`, `llama3`, or `neural-chat`.
  - **Hugging Face**: Offline fallback using `google/flan-t5-base`.
- **⚡ Advanced Hybrid RAG Pipeline**:
  - **Dense Vector Search**: FAISS `IndexFlatIP` with `sentence-transformers/all-MiniLM-L6-v2`.
  - **Sparse Keyword Search**: BM25 ranking for exact threat identifier matching.
  - **Cross-Encoder Reranking**: Re-scores candidate chunks using `BAAI/bge-reranker-v2-m3`.
  - **Query Expansion**: Expands cyber queries for higher recall across report collections.
- **🔍 Automated IOC & Entity Extraction**:
  - RegEx pattern engine + spaCy NER for IPv4/IPv6 addresses, domain names, URLs, MD5/SHA256 hashes, and CVE identifiers (`CVE-XXXX-YYYY`).
  - Automated threat actor (APT28, APT44, Lazarus, etc.) and malware family tagging.
- **🕸️ Knowledge Graph & ATT&CK Mapping**:
  - Maps identified TTPs to the **MITRE ATT&CK Matrix**.
  - Constructs graph relationships between Threat Actors → Exploited CVEs → Payload Hashes → Target Sectors.
- **📋 Executive Summarizer**:
  - One-click executive threat briefs with key risk assessments, victim demographics, and recommended mitigation actions.
- **🎨 Glassmorphic Dark UI**:
  - Custom Streamlit dark theme (`#090d16` canvas) with glowing status indicators, source citations, and tabbed analytics navigation.

---

## 📁 Repository Structure

```text
cybermind/
├── app.py                      ← Main application launcher
├── requirements.txt            ← Python dependency manifest
├── evaluate.py                 ← QA benchmark evaluation script
├── .env.example                ← Environment configuration template
│
├── backend/
│   ├── api/                    ← FastAPI service endpoints
│   ├── config/                 ← Settings manager (Pydantic BaseSettings)
│   ├── embeddings/             ← SentenceTransformers factory
│   ├── extraction/             ← RegEx & spaCy IOC pattern engine
│   ├── ingestion/              ← PDF & text processors, semantic chunker
│   ├── knowledge_graph/        ← NetworkX entity-relation graph builder
│   ├── llm/                    ← Gemini, OpenRouter, Ollama, HF backend adapters
│   ├── rag/                    ← Hybrid searcher, cross-encoder reranker, RAG pipeline
│   ├── services/               ← Chat, Document, IOC, and Summary services
│   ├── summarization/          ← Threat report summarizer engine
│   └── vectorstore/            ← FAISS & Chroma vector database wrappers
│
├── frontend/
│   ├── pages/                  ← Multi-tab Streamlit dashboard implementation
│   ├── static/                 ← Dark glassmorphic CSS stylesheet (style.css)
│   └── streamlit_app.py        ← Frontend initialization entry point
│
├── pdfs/                       ← Pre-packaged sample CTI threat reports (.pdf)
└── prompts/                    ← System prompts for Q&A and Summarizer engines
```

---

## 🚀 Quick Start

### 1. Environment Setup

```bash
# Clone repository
git clone https://github.com/Yuthish231/CyberMind.git
cd cybermind

# Create and activate virtual environment
python -m venv venv

# On Windows:
venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download spaCy model for IOC entity extraction
python -m spacy download en_core_web_sm
```

### 2. Configure Environment Variables

Copy the example environment file to `.env`:

```bash
cp .env.example .env
```

Open `.env` and set your preferred LLM provider:

```env
# Example: Google Gemini Setup (Recommended)
CYBERMIND_LLM_PROVIDER=gemini
CYBERMIND_GEMINI_API_KEY=AIzaSy...your_gemini_api_key_here
CYBERMIND_GEMINI_MODEL=gemini-1.5-flash
```

*(For free local inference, set `CYBERMIND_LLM_PROVIDER=ollama` and run `ollama run mistral`)*

### 3. Launch Application

```bash
streamlit run app.py
```

Navigate to `http://localhost:8501` in your browser.

---

## 📊 RAG & Evaluation Pipeline

Run the built-in cybersecurity QA benchmark script to evaluate retrieval accuracy:

```bash
# Evaluate against uploaded PDF threat report
python evaluate.py --report pdfs/CyberMind_Simulated_APT44_Threat_Report.pdf --top-k 5

# General evaluation test
python evaluate.py
```

Target benchmark accuracy: **>85% semantic QA precision** on threat intelligence queries. Results are exported to `eval_results.json`.

---

## 🛡️ Security & Privacy Notice

- All local PDF processing and vector indexing occur on your host machine.
- Private credentials placed in `.env` are excluded from version control via `.gitignore`. Never commit API keys to public repositories.

---

## 📜 License

Academic Project — Developed for NLP Mini-Project (2024–25). Educational use only.
