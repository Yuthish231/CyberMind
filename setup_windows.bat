@echo off
REM =====================================================
REM CyberMind - Quick Start Script for Windows
REM Install dependencies + Download spaCy model
REM =====================================================

echo.
echo 🛡️  CyberMind - Setup Script
echo =====================================================
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ❌ Python not found. Please install Python 3.9+ from python.org
    pause
    exit /b 1
)

echo ✅ Python detected
echo.

REM Create venv if it doesn't exist
if not exist "venv" (
    echo 📦 Creating virtual environment...
    python -m venv venv
    echo ✅ Virtual environment created
    echo.
) else (
    echo ✅ Virtual environment already exists
    echo.
)

REM Activate venv
echo 🔄 Activating virtual environment...
call venv\Scripts\activate.bat

REM Install requirements
echo.
echo 📥 Installing Python packages...
echo This may take 2-3 minutes on first run...
echo.
pip install -r requirements.txt --quiet
if errorlevel 1 (
    echo ❌ Failed to install requirements
    pause
    exit /b 1
)
echo ✅ Packages installed

REM Download spaCy model
echo.
echo 📚 Downloading spaCy NER model...
python -m spacy download en_core_web_sm --quiet
echo ✅ spaCy model downloaded

echo.
echo =====================================================
echo ✅ SETUP COMPLETE!
echo =====================================================
echo.
echo 📖 NEXT STEPS:
echo.
echo Option A: Use Ollama (RECOMMENDED - Best Performance)
echo   1. Download from https://ollama.ai
echo   2. Run: ollama run mistral
echo   3. Start CyberMind: streamlit run app.py
echo.
echo Option B: Use Hugging Face (No extra setup needed)
echo   1. Start CyberMind: streamlit run app.py
echo   2. App auto-downloads model on first run
echo.
echo 👉 For detailed setup, see: SETUP_FREE_LLM.md
echo.
echo =====================================================
echo.
pause
