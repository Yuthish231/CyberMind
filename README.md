# 🛡️ CyberMind v2 — RAG-Powered Threat Intelligence Platform

> **22PC22 Naveen R · 22PC40 Yuthish P**  
> NLP Project | 2024–25

---

## 📌 Overview

**CyberMind v2** is an enterprise-grade Retrieval-Augmented Generation (RAG) platform designed for cybersecurity analysts. It processes unstructured CTI (Cyber Threat Intelligence) reports—PDFs, text files, advisories—to enable fast, grounded natural language Q&A, automated Indicator of Compromise (IOC) extraction, MITRE ATT&CK technique mapping, and executive threat summarization.

---

## ✨ Key Features

- **🤖 Multi-Provider LLM Architecture**:
  - **Google Gemini**: Recommended cloud option. Defaults to `gemini-3.5-flash-lite` (has a free tier) via the official `google-genai` SDK.
  - **OpenRouter**: Free models through `openrouter/free` (a free API key is required).
  - **Ollama**: 100% offline, local inference via `mistral`, `llama3`, or `neural-chat`.
  - **OpenAI / Anthropic**: Optional; install `openai` or `anthropic` and set the key.
  - **Hugging Face**: Offline fallback using `google/flan-t5-base`.
  - **No LLM at all**: Answers and summaries are extracted from the documents, with the reason shown.
- **⚡ Advanced Hybrid RAG Pipeline**:
  - **Dense Vector Search**: FAISS `IndexFlatIP` with `sentence-transformers/all-MiniLM-L6-v2`.
  - **Sparse Keyword Search**: BM25 ranking for exact threat identifier matching.
  - **Cross-Encoder Reranking**: Re-scores candidate chunks using `cross-encoder/ms-marco-MiniLM-L6-v2` (`BAAI/bge-reranker-v2-m3` optional, GPU recommended).
  - **Query Expansion**: Expands cyber queries for higher recall across report collections.
- **🔍 Automated IOC & Entity Extraction**:
  - RegEx pattern engine + spaCy NER for IPv4/IPv6 addresses, domain names, URLs, MD5/SHA1/SHA256 hashes, CVSS scores and CVE identifiers, including defanged forms (`hxxp://`, `evil[.]com`).
  - Automated threat actor (APT28, APT44, Lazarus, etc.) and malware family tagging.
- **🕸️ Knowledge Graph & ATT&CK Mapping**:
  - Maps identified TTPs to the **MITRE ATT&CK Matrix**.
  - Links Threat Actors → Malware, CVEs and Techniques, and Malware → IPs and Domains, within each report.
- **📋 Executive Summarizer**:
  - One-click executive threat briefs with key risk assessments, victim demographics, and recommended mitigation actions.
- **🎨 Neo-Brutalist UI**:
  - Custom high-contrast Streamlit theme with live engine status, source citations, and tabbed analytics navigation.

---

## 📁 Repository Structure

```text
cybermind/
├── app.py                      ← Main application launcher
├── requirements.txt            ← Python dependency manifest
├── evaluate.py                 ← QA benchmark evaluation script
├── tests/                      ← Unit, regression, API, UI and monkey tests
├── .env.example                ← Environment configuration template
│
├── backend/
│   ├── bootstrap.py            ← Component wiring shared by the UI, API and evaluate.py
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
│   ├── views/                  ← Multi-tab Streamlit dashboard implementation
│   ├── static/                 ← CSS stylesheet (style.css)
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
CYBERMIND_GEMINI_API_KEY=your_gemini_api_key_here
CYBERMIND_GEMINI_MODEL=gemini-3.5-flash-lite
```

Get a key at <https://aistudio.google.com/apikey>. *(For free local inference, set `CYBERMIND_LLM_PROVIDER=ollama` and run `ollama pull mistral`)*

> Providers retire models regularly. If the sidebar or an answer reports a `404` for the model, set a current one in `.env`.

### 3. Launch Application

```bash
streamlit run app.py
```

Navigate to `http://localhost:8501` in your browser. The first start downloads the embedding and re-ranking models (about 200 MB).

### 4. REST API (optional)

```bash
uvicorn backend.api.main:app --port 8000
```

Interactive documentation is at `http://localhost:8000/docs`. The API has no authentication: keep it on a trusted network.

---

## 📊 Evaluation & Tests

Measure retrieval and answer quality on the bundled reports (uses a temporary index, so documents in the app are not touched):

```bash
python evaluate.py                                                              # all bundled reports
python evaluate.py --report pdfs/CyberMind_Simulated_APT44_Threat_Report.pdf    # one report
python evaluate.py --report my_report.pdf --qa my_questions.json                # your own
```

Target: **≥85%** of the expected facts present in the answers. Results are exported to `eval_results.json`.

Run the test suite (no API key or LLM needed):

```bash
pytest
```

---

## 📦 Dependencies & Cost

| Package | Purpose | Cost |
|---------|---------|------|
| `streamlit` | Web UI | FREE |
| `sentence-transformers` | Text embeddings | FREE |
| `faiss-cpu` | Vector similarity search | FREE |
| `google-genai` | Gemini client | FREE (free tier) |
| `pdfplumber` / `PyMuPDF` | PDF text extraction | FREE |
| `spacy` | Named Entity Recognition | FREE |
| `requests` | HTTP client for Ollama | FREE |
| `transformers` | HF models (fallback) | FREE |
| `pandas` / `numpy` | Data handling | FREE |
| **Ollama (external)** | Local LLM inference | **FREE** (mistral 7B) |

---

## 🛡️ Security & Privacy Notice

- PDF processing and vector indexing occur on your host machine. With a cloud LLM (Gemini, OpenRouter, OpenAI, Anthropic), the passages retrieved for a question are sent to that provider; use Ollama to keep everything local.
- Private credentials placed in `.env` are excluded from version control via `.gitignore`. Never commit API keys to public repositories.

---

## 📜 License

Academic Project — Developed for NLP Mini-Project (2024–25). Educational use only.
