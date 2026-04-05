# 🚀 CyberMind - Start Here!

## What Is CyberMind?

A **FREE** threat intelligence assistant that:
- 📂 Uploads PDFs/TXTs of threat reports
- 💬 Asks questions → Gets AI-powered answers
- 🔍 Extracts IOCs (IPs, CVEs, malware, threat actors)
- 📋 Summarizes documents
- 📁 Searches through indexed chunks

**Zero API costs. Works offline. Fully open-source.**

---

## ⚡ 5-Minute Setup

### Step 1: Python Setup (2 min)
**Windows:**
```
Double-click: setup_windows.bat
```

**Mac/Linux:**
```bash
bash setup.sh
```

*This installs all Python packages*

### Step 2: Get Free AI (2 min)

**Option A: Ollama (Easier, Better)**
1. Download from https://ollama.ai
2. Open terminal, run:
```bash
ollama run mistral
```
*This downloads a 4GB model once and keeps running*

**Option B: Auto (No download)**
- Just skip this, app uses HuggingFace
- Slower but works automatically

### Step 3: Run App (1 min)
```bash
streamlit run app.py
```

Open browser to: `http://localhost:8501`

**That's it! You're done.** ✅

---

## What Can You Do?

### 💬 Chat Tab
Upload a threat report PDF/TXT. Ask questions about it.
- "What is APT28?"
- "List all CVEs mentioned"
- "Summarize the attack methodology"

Gets AI answers with source citations!

### 🔍 IOC Extraction Tab
Automatically find all:
- 🌐 IP addresses
- 🏷️ Domain names  
- 🔐 Hashes (MD5, SHA256)
- 🐛 CVE IDs
- 👾 Malware names
- 👤 Threat actors

Exports to CSV!

### 📋 Summarizer Tab
Click one button → Get executive brief of all documents.

### 📁 Documents Tab
Browse all indexed chunks, search by keyword.

### ℹ️ About Tab
Learn about the architecture.

---

## Which Option to Choose?

### 🟢 Want Best Quality? → **Ollama (Recommended)**
```bash
# Takes 5 minutes to setup
# Mistral 7B model: Fast, good quality, most reliable
ollama run mistral

# Keep running in background
# Then: streamlit run app.py
```

### 🟡 Don't Want to Download? → **Hugging Face**
```bash
# No setup needed!
# Just run:
streamlit run app.py

# App auto-downloads (slower but works)
```

### 🔴 Just Want to Test? → **Demo Mode**
```bash
# Don't have either?
streamlit run app.py

# Still works! Uses keyword extraction
# Not as good but functional
```

---

## Real-World Examples

### Example 1: Analyze an APT Report
```
📂 Upload APT28_report.pdf (sidebar)
Click "Ingest"

💬 Chat:
You: "What are the main C2 servers used?"
CyberMind: "Based on the report, the C2 servers are..."
           [Source: APT28_report.pdf, Chunk #5]

You: "Extract all IOCs"
🔍 IOC Extractor: Shows 47 IPs, 12 domains, 6 CVEs (download as CSV)

📋 Summarizer: Generates 2-page executive brief
```

### Example 2: Quick Threat Intel
```
🔍 IOC Extractor Tab
Paste raw threat intel text
→ Auto-extracts all indicators

OR

📁 Documents
Uploaded 5 reports
Search: "lateral movement"
→ Shows all relevant chunks

You can also drag-drop multiple PDFs!
```

---

## Troubleshooting

### "Connection refused" or "Ollama not found"
**Solution:** Make sure Ollama is running
```bash
# In another terminal:
ollama run mistral
# Keep this terminal open!
```

### "App is slow, getting basic answers"
**Solution:** Using HuggingFace fallback (slower)
- Install Ollama for better speed/quality
- Or wait (HF works, just slower)

### "I don't want Ollama"
**Solution:** No problem!
- App works with HuggingFace (auto-downloads)
- Just run `streamlit run app.py`
- Slower but completely FREE and offline

### "Model download failed"
**Solution:** Check space/internet
- Mistral needs ~4GB disk
- If limited, use `neural-chat:3.8b` (smaller model)
```bash
ollama run neural-chat:3.8b
```

### "Chat returns random answers"
**Solution:** Make sure to:
1. Upload PDF first (sidebar)
2. Click "Ingest" button
3. Wait for success message
4. Then chat (needs context)

---

## File Guide

| File | Purpose | Read If... |
|------|---------|-----------|
| `QUICKSTART.md` | 5-min guide | You want fastest setup |
| `SETUP_FREE_LLM.md` | Detailed setup | You need help installing |
| `README.md` | Project overview | You want to understand the project |
| `COMPLETE_SUMMARY.md` | Technical deep-dive | You're curious about changes |
| `MIGRATION_COMPLETE.md` | What changed | You were here before the refactor |

---

## Key Stats

| Metric | Value |
|--------|-------|
| **Cost to run** | $0 (FREE) |
| **Setup time** | 5 minutes |
| **Disk space** | 5GB (one-time) |
| **Internet needed** | Only for downloads, then offline ✅ |
| **Model quality** | Good (Mistral 7B) |
| **Privacy** | Excellent (local only) |

---

## What You Get

✅ RAG system for threat reports  
✅ AI-powered Q&A  
✅ Automatic IOC extraction  
✅ Document summarization  
✅ Zero API costs  
✅ Fully offline  
✅ Easy to use  
✅ Extensible code  

---

## Advanced (Optional)

### Use Different Model
```bash
ollama run neural-chat         # Better at Q&A
ollama run llama2              # Higher quality
ollama run openhermes          # Sharp reasoning

# Then in app:
export OLLAMA_MODEL=neural-chat
streamlit run app.py
```

### Run with GPU
Ollama auto-detects NVIDIA CUDA. Just needs NVIDIA drivers.

### Custom Ollama Port
```bash
export OLLAMA_URL=http://localhost:12345
export OLLAMA_MODEL=mistral
streamlit run app.py
```

### Test Quality
```bash
python evaluate.py --report your_file.pdf
```

---

## Support

**Stuck?** Check these in order:
1. Read `QUICKSTART.md` (this file)
2. Read `SETUP_FREE_LLM.md` (detailed guide)
3. Check "Troubleshooting" above
4. Run `python evaluate.py` to test

---

## Next Steps

1. ✅ Run setup script
2. ✅ Download Ollama
3. ✅ Run `ollama run mistral`
4. ✅ Run `streamlit run app.py`
5. ✅ Upload PDF
6. ✅ Ask questions
7. 🎉 Enjoy exploring!

---

## One More Thing

**Everything is FREE.** No hidden costs, no API charges, no subscriptions.

**It works offline.** Upload once, use offline forever.

**It's simple.** Streamlit UI, just click and upload.

**It's powerful.** Local AI with zero compromises.

---

**Ready? Start with Step 1 above!** 🚀

*Happy threat hunting!*
