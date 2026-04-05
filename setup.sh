#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════
#  CyberMind Setup Script
#  Run: bash setup.sh
# ═══════════════════════════════════════════════════════

set -e

echo ""
echo "🛡️  CyberMind Setup"
echo "════════════════════════════════"

# Python version check
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python: $python_version"

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment…"
    python3 -m venv venv
fi

# Activate
source venv/bin/activate

echo "Installing dependencies…"
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "Downloading spaCy model…"
python -m spacy download en_core_web_sm -q || echo "[WARN] spaCy model download failed — NER will use regex only"

# Create data dir
mkdir -p data/faiss_index

echo ""
echo "════════════════════════════════"
echo "✅ Setup complete!"
echo ""
echo "📖 NEXT STEPS:"
echo ""
echo "Option A: Use Ollama (RECOMMENDED)"
echo "  1. Download from https://ollama.ai"
echo "  2. Run: ollama run mistral"
echo "  3. Start CyberMind: streamlit run app.py"
echo ""
echo "Option B: Use Hugging Face (No extra setup)"
echo "  1. Start CyberMind: streamlit run app.py"
echo "  2. App auto-downloads model"
echo ""
echo "👉 Full guide: see SETUP_FREE_LLM.md"
echo "════════════════════════════════"
echo ""
