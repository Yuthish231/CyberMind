# 🛡️ CyberMind: RAG-based Threat Intelligence Assistant

> **22PC22 Naveen R · 22PC40 Yuthish P**  
> NLP Mini-Project | 2024–25

---

## Overview

**CyberMind** is a full-stack Retrieval-Augmented Generation (RAG) system for cybersecurity analysts.  
Upload any PDF/TXT threat report, ask natural language questions, extract IOCs, and get instant AI-powered summaries — all in a slick dark-themed web UI.

---

## Project Structure

```
cybermind/
├── app.py                  ← Streamlit entry point
├── requirements.txt        ← All Python dependencies
├── evaluate.py             ← QA benchmark evaluation script
│
├── utils/
│   ├── document_processor.py   ← PDF/TXT ingestion + chunking
│   ├── vector_store.py         ← FAISS embeddings + search
│   ├── ner_extractor.py        ← IOC extraction (regex + spaCy)
│   ├── llm_handler.py          ← GPT / Claude / fallback LLM
│   └── summarizer.py           ← One-click report summarization
│
├── ui/
│   └── dashboard.py            ← All Streamlit tabs + sidebar
│
├── static/
│   └── style.css               ← Dark cyber-themed UI styles
│
└── data/
    └── faiss_index/            ← Persisted vector index (auto-created)
```

---

## Quick Start

### 1. Install dependencies

```bash
# Create a virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows

# Install packages
pip install -r requirements.txt

# Download spaCy NER model
python -m spacy download en_core_web_sm
```

### 2. Setup FREE Local LLM (Choose ONE)

**Option A: Ollama (RECOMMENDED)**
- Download from [ollama.ai](https://ollama.ai)
- Run: `ollama run mistral`
- Done! App auto-detects it.

**Option B: Hugging Face FLAN-T5**
- No setup needed, auto-downloads on first run
- Slower on CPU but works 100% offline

👉 **See [SETUP_FREE_LLM.md](SETUP_FREE_LLM.md) for detailed instructions!**

### 3. Launch the app

```bash
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

**That's it! No API keys, no costs, fully offline!** 🎉

---

## Features

| Feature | Description |
|---------|-------------|
| 📂 Document Ingestion | Upload PDF / TXT threat reports; auto-chunked + indexed |
| 💬 RAG Chat | Natural language Q&A with source citations using FREE local LLMs |
| 🔍 IOC Extraction | Regex + spaCy NER for IPs, CVEs, hashes, malware, actors |
| 📋 Summarizer | One-click executive brief using FREE local LLMs |
| 📁 Chunk Browser | Browse, filter, and inspect all indexed document chunks |
| ⚙️ Configurable | Adjustable top-k, no API keys needed |
| ⬇️ Exports | Download IOCs as CSV, summaries as Markdown |
| 🚀 Fully Offline | Works completely offline with Ollama |
| 💰 Cost-Free | Zero API costs, zero API keys, zero internet required |

---

## Methodology

### 1. Document Ingestion & Preprocessing
- Supports **PDF** (pdfplumber / PyMuPDF) and **TXT/MD** formats
- Cleans headers, footers, page numbers, TLP labels
- Splits into overlapping chunks (500 words, 100-word overlap)

### 2. Embedding & Vector Indexing
- Uses `sentence-transformers/all-MiniLM-L6-v2` (384-dim, fast)
- FAISS `IndexFlatIP` with L2-normalised embeddings (cosine similarity)
- Index persisted to `data/faiss_index/` for session reuse

### 3. Query Processing & Retrieval
- Query → embedding → cosine similarity search on FAISS index
- Returns top-k most semantically relevant chunks

### 4. Response Generation
- Retrieved chunks + query → Local LLM (Ollama Mistral or Hugging Face FLAN-T5)
- Grounded answers with `[Source: filename, Chunk #N]` citations
- **Completely FREE, no API costs, works offline**
- Graceful fallback to extractive answers if no LLM available

### 5. IOC Extraction (NER)
- 12+ IOC regex patterns: IPs, domains, URLs, MD5/SHA/SHA256 hashes, CVEs, MITRE ATT&CK technique IDs, registry keys, file paths
- Keyword matching for 30+ threat actors (APT28, Lazarus, etc.)
- Keyword matching for 30+ malware families (Emotet, Cobalt Strike, etc.)
- Optional spaCy ORG/PERSON/GPE entity extraction

---

## Knowledge Sources

- **Mandiant APT Reports** – APT1, APT28, APT41 public PDFs
- **CISA Advisories** – https://www.cisa.gov/resources-tools/resources
- **NVD/NIST CVE Database** – https://nvd.nist.gov/
- **MITRE ATT&CK** – https://attack.mitre.org/
- **CrowdStrike Intelligence Reports** – Publicly released research

---

## Evaluation

Run the built-in QA benchmark:

```bash
# With threat reports for context:
python evaluate.py --report path/to/apt28_report.pdf --top-k 5

# Without reports (tests general coverage):
python evaluate.py
```

**Target:** >85% semantic accuracy on cybersecurity QA benchmark.  
Results are saved to `eval_results.json`.

---

## Dependencies

| Package | Purpose | Cost |
|---------|---------|------|
| `streamlit` | Web UI | FREE |
| `sentence-transformers` | Text embeddings | FREE |
| `faiss-cpu` | Vector similarity search | FREE |
| `pdfplumber` / `PyMuPDF` | PDF text extraction | FREE |
| `spacy` | Named Entity Recognition | FREE |
| `requests` | HTTP client for Ollama | FREE |
| `transformers` | HF models (fallback) | FREE |
| `pandas` / `numpy` | Data handling | FREE |
| **Ollama (external)** | Local LLM inference | **FREE** (mistral 7B) |
| ~~`openai`~~ | ~~GPT-4o-mini~~ | ~~$$~~ ❌ REMOVED |
| ~~`anthropic`~~ | ~~Claude~~ | ~~$$~~ ❌ REMOVED |

---

## 💰 Cost Analysis

**Before (with OpenAI/Claude):**
- Chat: $0.001-$0.005 per message
- 100 queries: $0.10-$0.50
- 1000 queries: $1.00-$5.00
- 10,000 queries: $10-$50

**After (with Ollama/HF):**
- Chat: $0 (completely free)
- 100 queries: $0
- 1000 queries: $0
- 10,000 queries: $0
- **Annual savings: 100%** 🎉

Only costs: Your computer's electricity (~5-10W for Ollama, negligible)

---

## License

Academic project — for educational use only.
