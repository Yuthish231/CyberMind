.PHONY: install run run-api test lint format type-check clean docker-build docker-up model

# ── Setup ─────────────────────────────────────────────────────────
install:
	pip install -r requirements.txt
	python -m spacy download en_core_web_sm || true
	@echo "✅ Dependencies installed"

install-dev: install
	pip install black ruff mypy pytest pytest-cov
	@echo "✅ Dev dependencies installed"

# ── Run ───────────────────────────────────────────────────────────
run:
	streamlit run frontend/streamlit_app.py

run-legacy:
	streamlit run app.py

run-api:
	uvicorn backend.api.main:app --host 0.0.0.0 --port 8000 --reload

# ── Ollama ────────────────────────────────────────────────────────
model:
	ollama pull mistral
	@echo "✅ Mistral model ready"

# ── Testing ───────────────────────────────────────────────────────
test:
	pytest tests/ -v --tb=short

test-cov:
	pytest tests/ --cov=backend --cov-report=html --cov-report=term-missing

# ── Code Quality ──────────────────────────────────────────────────
lint:
	ruff check backend/ frontend/ tests/

format:
	black backend/ frontend/ tests/
	ruff check --fix backend/ frontend/ tests/

type-check:
	mypy backend/ --ignore-missing-imports

check: lint type-check test
	@echo "✅ All checks passed"

# ── Docker ────────────────────────────────────────────────────────
docker-build:
	docker build -t cybermind:v2 .

docker-up:
	docker-compose up -d --build

docker-down:
	docker-compose down

docker-logs:
	docker-compose logs -f

# ── Clean ─────────────────────────────────────────────────────────
clean:
	rm -rf __pycache__ .pytest_cache .mypy_cache .ruff_cache
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	@echo "✅ Cleaned"

clean-data:
	rm -rf data/faiss_index/* data/chroma/*
	@echo "✅ Vector store cleared"

# ── Evaluation ────────────────────────────────────────────────────
eval:
	python -c "from backend.evaluation.evaluator import RAGEvaluator; print('Evaluator ready')"

# ── Help ──────────────────────────────────────────────────────────
help:
	@echo "CyberMind v2 — Available Commands"
	@echo "=================================="
	@echo "  make install      Install dependencies"
	@echo "  make run          Start Streamlit UI"
	@echo "  make run-api      Start FastAPI server"
	@echo "  make test         Run test suite"
	@echo "  make lint         Check code quality"
	@echo "  make format       Auto-format code"
	@echo "  make docker-up    Launch with Docker"
	@echo "  make model        Pull Mistral model (Ollama)"
	@echo "  make clean        Remove caches"
