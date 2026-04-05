# 🛡️ CyberMind — FREE LLM Setup Guide

**CyberMind has been completely updated to use FREE local LLMs instead of paying $$ for OpenAI/Claude!**

---

## ✅ Quick Setup (5 minutes)

### Option 1: Ollama (RECOMMENDED — Easiest & Fastest)

**Why Ollama?**
- ✅ Completely local (no internet calls)
- ✅ No API keys needed
- ✅ Fast inference (mistral 7B ~50ms per token on GPU)
- ✅ Works offline

**Step 1: Install Ollama**
- Download from: https://ollama.ai
- Mac/Linux/Windows installers available

**Step 2: Download a model**
```bash
ollama run mistral
```
This downloads the Mistral 7B model (~4GB) and starts serving.

**Step 3: Run CyberMind**
```bash
streamlit run app.py
```
CyberMind automatically detects Ollama and uses it! ✨

**Available Models to Try (all ~4-7GB):**
```bash
ollama run mistral              # Best balance (default)
ollama run neural-chat          # Better for Q&A
ollama run llama2               # Good quality
ollama run openhermes           # Sharp, reasoning
```

**Changing Models:**
```bash
# Set environment variable before running CyberMind
export OLLAMA_MODEL=neural-chat
streamlit run app.py
```

---

### Option 2: Hugging Face Transformers (Alternative)

**When to use:**
- Ollama not available
- Want lighter memory footprint
- CPU-only setup (slower)

**Setup:**
```bash
pip install -r requirements.txt
streamlit run app.py
```

App automatically downloads `google/flan-t5-base` on first run.

**Pros:** Works offline, no setup  
**Cons:** Slower (~500ms per token on CPU), smaller model

---

## 🚀 Full Installation Steps

### 1. Create Virtual Environment
```bash
# Windows
python -m venv venv
venv\Scripts\activate

# Mac/Linux
python3 -m venv venv
source venv/bin/activate
```

### 2. Install Python Dependencies
```bash
pip install -r requirements.txt

# Download spaCy NER model (optional, improves IOC extraction)
python -m spacy download en_core_web_sm
```

### 3. Setup Free Local LLM

**Choose ONE:**

**A) Ollama (Recommended)**
```bash
# Install from https://ollama.ai
# Then download a model
ollama run mistral
# Keep this terminal running!
```

**B) Hugging Face (No extra install needed)**
- Auto-downloads on first run
- Slower but works offline

### 4. Run CyberMind
```bash
streamlit run app.py
```

Open http://localhost:8501 in your browser.

---

## 📊 Performance Comparison

| Feature | Ollama (Mistral) | HF Transformers | OpenAI (OLD) |
|---------|------------------|-----------------|-------------|
| **Cost** | FREE ✅ | FREE ✅ | $ per request ❌ |
| **API Key** | None ✅ | None ✅ | Required ❌ |
| **Speed** | Fast (~50ms/token) | Slow (~500ms/token) | Fast | 
| **Quality** | Good | Basic | Excellent |
| **Setup** | 2 minutes | 0 (auto) | Manual ❌ |
| **Offline** | Yes ✅ | Yes ✅ | No ❌ |
| **Memory** | 4-7GB | 2GB | N/A |

---

## 🆘 Troubleshooting

### "Ollama connection refused"
- Make sure Ollama is running: `ollama list`
- Check it's listening: `curl http://localhost:11434/api/tags`
- If not, restart: `ollama run mistral`

### "Model not found"
```bash
# List available models
ollama list

# Download new model
ollama pull neural-chat

# Use it
export OLLAMA_MODEL=neural-chat
streamlit run app.py
```

### "Out of memory (OOM)"
- Try smaller model: `ollama run neural-chat:3.8b`
- Or increase swap space
- Or use Hugging Face (smaller models)

### App runs but LLM is slow
- Check system resources: `htop` / Task Manager
- Reduce `top-k` in settings (fewer chunks = faster)
- Use faster model: `ollama run neural-chat`

### Getting keyword-based answers (fallback mode)
- LLM not detected properly
- Make sure Ollama is running: `ollama list`
- Check port: `curl http://localhost:11434/api/tags`
- Restart app: `streamlit run app.py`

---

## 🎯 What Works

### ✅ Chat Tab
- Upload PDFs/TXTs
- Ask questions
- Get LLM-generated answers with source citations
- **Mode:** Ollama or Hugging Face

### ✅ IOC Extraction
- Regex patterns for IPs, CVEs, hashes, domains
- Threat actor/malware keyword matching
- spaCy NER for entities
- **No LLM needed** (pure regex/ML)

### ✅ Summarizer
- One-click document summaries
- Executive brief generation
- **Mode:** Ollama or Hugging Face

### ✅ Document Browser
- View all indexed chunks
- Search/filter by text
- **No LLM needed** (local search)

---

## 💡 Tips & Tricks

### 1. Use GPU (Faster)
If you have NVIDIA GPU + CUDA:
```bash
# Ollama auto-detects CUDA
ollama run mistral
```

### 2. Customize Ollama
Create `.ollama` config (requires Ollama dev setup) or use:
```bash
# Custom temperature (more creative)
# Note: Ollama doesn't expose temp in API easily, use env
export OLLAMA_TEMP=0.7
```

### 3. Multi-Model Setup
Run different Ollama instances on different ports:
```bash
# Terminal 1
OLLAMA_HOST=localhost:11434 ollama run mistral

# Terminal 2
OLLAMA_HOST=localhost:11435 ollama run neural-chat

# Then point CyberMind to one:
export OLLAMA_URL=http://localhost:11434
streamlit run app.py
```

### 4. Monitor Ollama
```bash
# See running model
ollama list

# See model info
ollama show mistral

# Stop model
ollama stop mistral
```

---

## 📈 Expected Performance

### Ollama (GPU)
- Chat response: 2-5 seconds
- Summary generation: 10-20 seconds
- Can handle documents with 100+ chunks

### Ollama (CPU)
- Chat response: 15-30 seconds
- Summary generation: 60+ seconds
- Better for <20 chunks

### Hugging Face
- Chat response: 30-60 seconds (CPU)
- Summary generation: 2-5 minutes
- Smaller model, shorter contexts

---

## 🔄 Evaluate System

Test CyberMind on sample cybersecurity questions:

```bash
# With a threat report
python evaluate.py --report sample_report.pdf --top-k 5

# Without (tests general knowledge)
python evaluate.py
```

Target: >85% accuracy on cybersecurity QA benchmark.

---

## ❓ FAQ

**Q: Can I use OpenAI/Claude anymore?**  
A: No, we removed those. They cost money! Ollama is free and better for your use case.

**Q: Will answers be as good?**  
A: Mistral 7B is surprisingly good. For threat intelligence (factual, grounded), it's often better than you'd expect.

**Q: Can I use Llama 2?**  
A: Yes! `ollama run llama2` (13B model, slower but higher quality)

**Q: What if I don't want to install Ollama?**  
A: HuggingFace auto-downloads FLAN-T5. It's slower but works!

**Q: How much disk space?**  
A: ~4-7GB for Ollama model, ~1GB for HF model, ~1GB for FAISS index.

**Q: Can I run on old laptop?**  
A: HF on CPU will work but be slow. For better experience, get Ollama + GPU.

---

## 🎓 Next Steps

1. **Setup:** Follow Option 1 (Ollama) above
2. **Verify:** `curl http://localhost:11434/api/tags`
3. **Run:** `streamlit run app.py`
4. **Test:** Upload a PDF, ask a question
5. **Enjoy:** No more API costs! 🎉

---

**Questions?** Check the README.md or run `python evaluate.py` to test.

*Last updated: 2024 | All FREE, fully local LLMs*
