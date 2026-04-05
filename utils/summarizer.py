"""
Summarizer
One-click summarization of threat intelligence documents.
Uses free local Ollama, optional OpenRouter (free Minimax M2.5), or HF transformers; falls back to extractive.
Completely FREE with local options! Optional OpenRouter API key for premium tier.
"""

import re
import os
import json
import requests
from typing import List, Dict, Any, Optional

# ── Free LLM detection ────────────────────────────────────────────────────────
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
OLLAMA_AVAILABLE = False
OLLAMA_TIMEOUT = 30  # REDUCED: 120s → 30s for faster fallback

try:
    resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)
    if resp.status_code == 200:
        OLLAMA_AVAILABLE = True
except:
    OLLAMA_AVAILABLE = False

# ── OpenRouter API (FREE tier for Minimax M2.5, optional for higher limits) ────
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_AVAILABLE = bool(OPENROUTER_API_KEY)  # Free tier works without key, but key enables higher rate limits

try:
    from transformers import pipeline
    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False


SUMMARIZE_PROMPT = """You are a cybersecurity threat intelligence analyst.
Summarize the following threat report excerpts into a structured executive brief.

Structure your summary as:
## Executive Summary
(2–3 sentence overview)

## Key Threat Actors
(bullet list if found)

## Attack Techniques & TTPs
(bullet list with MITRE ATT&CK references if available)

## Indicators of Compromise
(IPs, domains, hashes, CVEs found)

## Recommended Actions
(3–5 actionable mitigations)

Be concise, technical, and actionable.
"""


class Summarizer:
    """Summarize document chunks into an executive threat brief using FREE LLMs."""

    OLLAMA_MODEL = OLLAMA_MODEL

    def __init__(self):
        self._mode = "fallback"
        self._hf_model = None

        # Priority: Ollama (local) > OpenRouter (FREE tier) > HF (local) > Fallback
        if OLLAMA_AVAILABLE:
            self._mode = "ollama"
            print("[Summarizer] 🟢 Using Ollama (local, FREE)")
        elif OPENROUTER_AVAILABLE:
            self._mode = "openrouter"
            print(f"[Summarizer] 🟡 Using OpenRouter (free Minimax M2.5)")
        elif HF_AVAILABLE:
            try:
                self._hf_model = pipeline(
                    "text2text-generation",
                    model="google/flan-t5-base",
                    device=-1  # CPU
                )
                self._mode = "huggingface"
                print("[Summarizer] 🟠 Using HuggingFace FLAN-T5 (local, FREE but slower)")
            except Exception as e:
                print(f"[Summarizer] HF model load failed: {e}")
                self._mode = "fallback"
        else:
            print("[Summarizer] ⚫ Using extractive fallback (always available)")

    # ── Public API ────────────────────────────────────────────────────────────
    def summarize(self, chunks: List[Dict[str, Any]], max_chunks: int = 20) -> str:
        """Summarize a list of document chunks using FREE/optional LLMs."""
        if not chunks:
            return "No chunks available to summarize. Please upload documents first."

        # Use top max_chunks to stay within context window
        selected = chunks[:max_chunks]
        combined = "\n\n".join(
            f"[{c.get('source','doc')} | chunk {c.get('chunk_id',i)}]\n{c['text']}"
            for i, c in enumerate(selected)
        )

        if self._mode == "ollama":
            result = self._llm_summarize_ollama(combined, selected)
            return result if result else self._extractive_summary(selected)
        elif self._mode == "openrouter":
            result = self._llm_summarize_openrouter(combined, selected)
            return result if result else self._extractive_summary(selected)
        elif self._mode == "huggingface":
            result = self._llm_summarize_huggingface(combined, selected)
            return result if result else self._extractive_summary(selected)
        else:
            return self._extractive_summary(selected)

    # ── Ollama (Local, completely FREE) ───────────────────────────────────────
    def _llm_summarize_ollama(self, text: str, chunks: List[Dict] = None) -> str:
        """Summarize using local Ollama with SHORT timeout, fallback if unavailable."""
        try:
            resp = requests.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": self.OLLAMA_MODEL,
                    "prompt": f"{SUMMARIZE_PROMPT}\n\n{text[:12000]}",
                    "stream": False,
                    "temperature": 0.3,
                },
                timeout=OLLAMA_TIMEOUT,  # REDUCED: 120s → 30s
            )
            if resp.status_code == 200:
                result = resp.json()
                return result.get("response", "")
            else:
                print(f"[Ollama] HTTP {resp.status_code} - using fallback")
                return ""
        except requests.exceptions.Timeout:
            print(f"[Ollama summarize] Timeout after {OLLAMA_TIMEOUT}s - using fallback")
            return ""
        except requests.exceptions.ConnectionError:
            print("[Ollama summarize] Connection failed - using fallback")
            return ""
        except Exception as e:
            print(f"[Ollama summarize error] {e}")
            return ""

    # ── OpenRouter API (FREE tier, no API key required) ──────────────────────────
    def _llm_summarize_openrouter(self, text: str, chunks: List[Dict] = None) -> str:
        """Summarize using OpenRouter free Minimax M2.5 model (no key needed, key optional for rate limits)."""
        try:
            headers = {
                "Content-Type": "application/json",
                "HTTP-Referer": "https://github.com/cybermind-threat-intel",
                "X-Title": "CyberMind",
            }
            # Add API key if available (increases rate limits)
            if OPENROUTER_API_KEY:
                headers["Authorization"] = f"Bearer {OPENROUTER_API_KEY}"
            
            resp = requests.post(
                "https://openrouter.ai/api/v1/chat/completions",
                json={
                    "model": "minimax/minimax-m2.5",
                    "messages": [
                        {
                            "role": "user",
                            "content": f"{SUMMARIZE_PROMPT}\n\n{text[:8000]}"
                        }
                    ],
                    "temperature": 0.3,
                },
                headers=headers,
                timeout=45,
            )
            if resp.status_code == 200:
                result = resp.json()
                return result.get("choices", [{}])[0].get("message", {}).get("content", "")
            else:
                print(f"[OpenRouter] HTTP {resp.status_code} - using fallback")
                return ""
        except requests.exceptions.Timeout:
            print("[OpenRouter] Timeout (45s) - using fallback")
            return ""
        except Exception as e:
            print(f"[OpenRouter summarize error] {e}")
            return ""

    # ── Hugging Face Transformers (FREE, CPU mode) ────────────────────────────
    def _llm_summarize_huggingface(self, text: str, chunks: List[Dict] = None) -> str:
        """Summarize using HF, fallback if unavailable."""
        try:
            result = self._hf_model(
                f"{SUMMARIZE_PROMPT}\n\n{text[:12000]}",
                max_length=1000,
                do_sample=False
            )
            return result[0]["generated_text"] if result else ""
        except Exception as e:
            print(f"[HF summarize error] {e}")
            return ""

    # ── Extractive fallback ───────────────────────────────────────────────────
    def _extractive_summary(self, chunks: List[Dict[str, Any]]) -> str:
        """TF-IDF-inspired sentence scoring without external deps."""
        if not chunks:
            return "No chunks available to summarize. Please upload documents first."
            
        all_text  = " ".join(c["text"] for c in chunks)
        sentences = re.split(r"(?<=[.!?])\s+", all_text)

        # Simple keyword importance
        important_terms = [
            "attack", "malware", "ransomware", "phishing", "threat", "actor",
            "vulnerability", "exploit", "CVE", "IOC", "indicator", "campaign",
            "backdoor", "botnet", "C2", "command", "control", "lateral",
            "privilege", "escalation", "exfiltration", "persistence",
        ]

        scored = []
        for sent in sentences:
            if len(sent.split()) < 5:
                continue
            score = sum(1 for term in important_terms if term.lower() in sent.lower())
            scored.append((score, sent.strip()))

        scored.sort(reverse=True)
        top_sentences = [s for _, s in scored[:8]]

        sources = sorted({c.get("source", "unknown") for c in chunks})
        num_chunks = len(chunks)

        lines = [
            f"## Executive Summary (Extracted from {num_chunks} chunks)\n",
            f"*Source Documents: {', '.join(sources)}*\n",
            "---",
            "### Key Extracted Sentences\n",
        ]
        for sent in top_sentences:
            lines.append(f"- {sent}")

        lines += [
            "\n---",
            "*Tip: Install Ollama for AI-powered summaries. Run:* `ollama run mistral`",
        ]
        return "\n".join(lines)
