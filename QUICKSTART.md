# ⚡ CyberMind - Getting Started (5 Minutes)

## 🎯 TL;DR (Just Do This)

### Step 1: Setup Python (2 min)
```bash
# Windows
setup_windows.bat

# Mac/Linux  
bash setup.sh
```

### Step 2: Get Free LLM (2 min)
```bash
# Option A: Ollama (RECOMMENDED, best quality)
# 1. Download from https://ollama.ai (1 min)
# 2. Run in terminal:
ollama run mistral

# Option B: Auto (use HF)
# Skip this step, app auto-downloads
```

### Step 3: Run App (1 min)
```bash
streamlit run app.py
```

Open browser → `http://localhost:8501`

**Done! ✅**

---

## 📖 What Each Step Does

### `setup.sh` / `setup_windows.bat`
- Creates Python virtual environment
- Installs streamlit, FAISS, sentence-transformers, PDF libs
- Downloads spaCy NER model
- Takes ~2 minutes (first time)

### `ollama run mistral`
- Downloads Mistral 7B model (~4GB)
- Starts local LLM server on port 11434
- Keeps running in background
- Required only once (model cached)

### `streamlit run app.py`
- Starts CyberMind web UI
- Automatically detects Ollama
- Opens at http://localhost:8501

---

## 🔄 Each Time You Use CyberMind

```bash
# Terminal 1: Keep Ollama running
ollama run mistral

# Terminal 2: Run app
streamlit run app.py

# Browser: Open http://localhost:8501
# Done! Upload PDFs and ask questions
```

---

## ✨ What You Can Do Now

1. **Chat** 💬 - Upload threat reports, ask questions (LLM answers)
2. **Extract IOCs** 🔍 - Get IPs, CVEs, malware names, threat actors
3. **Summarize** 📋 - Auto-generate executive briefs
4. **Browse** 📁 - View all indexed document chunks
5. **Export** ⬇️ - Download IOCs as CSV, summaries as MD

---

## ❓ What If...

### "ollama: command not found"
→ Download from [ollama.ai](https://ollama.ai), install, restart terminal

### "Connection refused to localhost:11434"
→ Ollama not running. Run `ollama run mistral` in another terminal

### "App is slow / returning basic answers"
→ Using HuggingFace fallback. Install Ollama for better quality.

### "I don't want to install Ollama"
→ Works with HuggingFace (slower). Just run `streamlit run app.py` directly.

---

## 📚 More Info

- **Setup details:** See `SETUP_FREE_LLM.md`
- **What changed:** See `MIGRATION_COMPLETE.md`
- **Project overview:** See `README.md`
- **Test accuracy:** Run `python evaluate.py`

---

## 🚀 Pro Tips

```bash
# Use faster/different model
ollama run neural-chat

# Let app auto-detect (no Ollama)
# HF downloads on first run (slower)
streamlit run app.py

# Evaluate on sample QA
python evaluate.py

# Custom Ollama settings
export CYBERMIND_LLM_PROVIDER=ollama
export CYBERMIND_LLM_MODEL=llama3
export CYBERMIND_OLLAMA_URL=http://localhost:11434
streamlit run app.py
```

---

## 🎉 You're Done!

All setup, zero costs, fully working. Enjoy!

Questions? See detailed guides in project root.
