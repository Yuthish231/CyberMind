"""
LLM Handler
Sends retrieved context + user query to FREE local LLM (Ollama), free OpenRouter (Minimax M2.5),
or Hugging Face transformers, and returns a grounded, citation-backed answer.
Completely FREE! Optional OpenRouter API key for higher rate limits.
"""

import os
import json
import re
import requests
from typing import List, Dict, Any, Optional, Generator
from urllib.error import URLError

# ── Ollama detection ──────────────────────────────────────────────────────────
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
OLLAMA_TIMEOUT = 60  # Timeout for chat queries (more generous than summarizer)
OLLAMA_AVAILABLE = False

try:
    # Test if Ollama is running
    resp = requests.get(f"{OLLAMA_URL}/api/tags", timeout=2)
    if resp.status_code == 200:
        OLLAMA_AVAILABLE = True
except:
    OLLAMA_AVAILABLE = False

# ── OpenRouter API (FREE tier, optional key for rate limits) ──────────────────
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_AVAILABLE = True  # FREE tier works without key

# ── Hugging Face transformers fallback ────────────────────────────────────────
try:
    from transformers import pipeline
    HF_AVAILABLE = True
except ImportError:
    HF_AVAILABLE = False


# ── System prompt ─────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are CyberMind, an expert Threat Intelligence Analyst AI assistant.
You answer questions ONLY based on the provided document context.
If the answer is not found in the context, clearly say: "The provided documents do not contain sufficient information to answer this query."

Rules:
1. Always cite your sources using [Source: <filename>, Chunk #<id>] format inline.
2. Be precise and technical — use proper cybersecurity terminology.
3. Extract and highlight any IOCs (IPs, CVEs, malware names, TTPs) present in the context.
4. Structure responses with clear sections when appropriate.
5. Never hallucinate facts not in the context.
6. If context is partial, state what is known and what is uncertain.
"""

# ── Prompt builder ────────────────────────────────────────────────────────────

def _build_prompt(query: str, chunks: List[Dict[str, Any]], history: List[Dict]) -> str:
    context_parts = []
    for i, chunk in enumerate(chunks, 1):
        src = chunk.get("source", "unknown")
        cid = chunk.get("chunk_id", i)
        score = chunk.get("score", 0.0)
        context_parts.append(
            f"[Context {i}] Source: {src} | Chunk #{cid} | Relevance: {score:.3f}\n"
            f"{chunk['text']}\n"
        )
    context_block = "\n---\n".join(context_parts)

    history_block = ""
    if history:
        lines = []
        for turn in history[-6:]:          # last 3 exchanges
            role = "User" if turn["role"] == "user" else "CyberMind"
            lines.append(f"{role}: {turn['content']}")
        history_block = "\n".join(lines) + "\n\n"

    return (
        f"{history_block}"
        f"=== RETRIEVED CONTEXT ===\n{context_block}\n"
        f"=== END CONTEXT ===\n\n"
        f"User Query: {query}\n\n"
        f"Provide a detailed, well-cited answer based strictly on the context above."
    )


class LLMHandler:
    """
    Unified interface for free LLMs with streaming support.
    - Primary: Ollama (fully local, no internet required) 🟢
    - Secondary: OpenRouter (free Minimax M2.5, no key needed) 🟡
    - Tertiary: Hugging Face transformers (local, slower) 🟠
    - Fallback: Extractive (keyword-based, always works) ⚫
    """

    OLLAMA_MODEL = OLLAMA_MODEL

    def __init__(self):
        self._mode = "fallback"
        self._hf_model = None

        # Priority: Ollama (local) > OpenRouter (FREE) > HF (local) > Fallback
        if OLLAMA_AVAILABLE:
            self._mode = "ollama"
            print("[LLMHandler] 🟢 Using Ollama (local, FREE)")
        elif OPENROUTER_AVAILABLE:
            self._mode = "openrouter"
            print("[LLMHandler] 🟡 Using OpenRouter (free Minimax M2.5)")
        elif HF_AVAILABLE:
            try:
                self._hf_model = pipeline(
                    "text2text-generation",
                    model="google/flan-t5-base",
                    device=-1  # CPU
                )
                self._mode = "huggingface"
                print("[LLMHandler] 🟠 Using HuggingFace FLAN-T5 (local, slower)")
            except Exception as e:
                print(f"[LLMHandler] HF model load failed: {e}")
                self._mode = "fallback"
        
        if self._mode == "fallback":
            print("[LLMHandler] ⚫ Using extractive fallback (keyword-based)")

    # ── Public API ────────────────────────────────────────────────────────────
    @property
    def provider(self) -> str:
        return self._mode

    def query(
        self,
        user_query: str,
        chunks: List[Dict[str, Any]],
        history: Optional[List[Dict]] = None,
    ) -> str:
        """Synchronous query — returns complete answer string."""
        if not chunks:
            return (
                "⚠️ No relevant documents were found for your query. "
                "Please upload threat intelligence reports and try again."
            )

        history = history or []
        prompt  = _build_prompt(user_query, chunks, history)

        if self._mode == "ollama":
            result = self._query_ollama(prompt)
            # If Ollama failed or returned empty, try OpenRouter if available
            if not result or not result.strip():
                print("[LLMHandler.query] Ollama returned empty, trying OpenRouter if available")
                if OPENROUTER_AVAILABLE:
                    result = self._query_openrouter(prompt)
                    if result and result.strip():
                        return result
                # If OpenRouter failed too, use fallback
                return self._fallback_answer(user_query, chunks)
            return result
        elif self._mode == "openrouter":
            result = self._query_openrouter(prompt)
            # If OpenRouter failed or returned empty, use fallback
            if not result or not result.strip():
                print("[LLMHandler.query] OpenRouter returned empty, using fallback")
                return self._fallback_answer(user_query, chunks)
            return result
        elif self._mode == "huggingface":
            result = self._query_huggingface(prompt)
            # If HF failed or returned empty, use fallback
            if not result or not result.strip():
                print("[LLMHandler.query] HuggingFace returned empty, using fallback")
                return self._fallback_answer(user_query, chunks)
            return result
        else:
            return self._fallback_answer(user_query, chunks)

    def stream(
        self,
        user_query: str,
        chunks: List[Dict[str, Any]],
        history: Optional[List[Dict]] = None,
    ) -> Generator[str, None, None]:
        """Generator that yields answer tokens for streaming display."""
        if not chunks:
            yield (
                "⚠️ No relevant documents found. "
                "Please upload reports and retry."
            )
            return

        history = history or []
        prompt  = _build_prompt(user_query, chunks, history)
        
        response = ""
        response_started = False

        try:
            if self._mode == "ollama":
                for token in self._stream_ollama(prompt):
                    if token:  # Only yield if we have content
                        response += token
                        response_started = True
                        yield token
                
            elif self._mode == "openrouter":
                # OpenRouter doesn't support streaming in /api/v1/chat/completions with our model, use non-streaming
                or_result = self._query_openrouter(prompt)
                if or_result and or_result.strip():
                    response = or_result
                    response_started = True
                    yield or_result
                
            elif self._mode == "huggingface":
                for token in self._stream_huggingface(prompt):
                    if token:
                        response += token
                        response_started = True
                        yield token
            else:
                # Already in fallback mode - just generate answer
                fallback_result = self._fallback_answer(user_query, chunks)
                yield fallback_result
                return
        
        except Exception as e:
            print(f"[Stream Error] {e}")
            response_started = False
            response = ""
        
        # If streaming failed or returned nothing, use fallback
        if not response_started or not response.strip():
            print("[Stream] LLM returned empty or failed, yielding fallback answer")
            fallback_result = self._fallback_answer(user_query, chunks)
            yield fallback_result

    # ── Ollama (Local, completely FREE) ───────────────────────────────────────
    def _query_ollama(self, prompt: str) -> str:
        """Query local Ollama instance (no internet, no API key required)."""
        try:
            resp = requests.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": self.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": False,
                    "temperature": 0.2,
                },
                timeout=60,  # REDUCED: 120s → 60s to fail faster
            )
            if resp.status_code == 200:
                result = resp.json()
                return result.get("response", "")
            else:
                return ""
        except requests.exceptions.Timeout:
            print("[Ollama] Timeout (60s) - Ollama not responding, using fallback")
            return ""
        except requests.exceptions.ConnectionError:
            print("[Ollama] Connection failed - falling back to extractive mode")
            return ""
        except Exception as e:
            print(f"[Ollama error] {e}")
            return ""

    def _stream_ollama(self, prompt: str) -> Generator[str, None, None]:
        """Stream tokens from local Ollama."""
        try:
            resp = requests.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": self.OLLAMA_MODEL,
                    "prompt": prompt,
                    "stream": True,
                    "temperature": 0.2,
                },
                timeout=60,  # REDUCED: 120s → 60s to fail faster
                stream=True,
            )
            if resp.status_code == 200:
                for line in resp.iter_lines():
                    if line:
                        try:
                            chunk = json.loads(line)
                            if "response" in chunk:
                                yield chunk["response"]
                        except json.JSONDecodeError:
                            continue
            else:
                print(f"[Ollama] Error {resp.status_code} - falling back")
                yield ""
        except requests.exceptions.Timeout:
            print("[Ollama] Timeout (60s) - Ollama not responding, using fallback")
            yield ""
        except requests.exceptions.ConnectionError:
            print("[Ollama] Connection failed - using fallback mode")
            yield ""
        except Exception as e:
            print(f"[Ollama stream error] {e}")
            yield ""

    # ── OpenRouter API (FREE tier, no key required) ────────────────────────────────
    def _query_openrouter(self, prompt: str) -> str:
        """
        Query OpenRouter free Minimax M2.5 model (no API key required, key optional for rate limits).
        Completely free tier available: https://openrouter.ai/minimax/minimax-m2.5:free
        """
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
                            "content": prompt
                        }
                    ],
                    "temperature": 0.2,
                },
                headers=headers,
                timeout=45
            )
            if resp.status_code == 200:
                result = resp.json()
                # Extract content from choices[0].message.content
                try:
                    content = result.get("choices", [{}])[0].get("message", {}).get("content", "")
                    return content
                except (IndexError, KeyError, TypeError):
                    print("[OpenRouter] Could not parse API response")
                    return ""
            else:
                print(f"[OpenRouter] API Error {resp.status_code}: {resp.text[:100]}")
                return ""
        except requests.exceptions.Timeout:
            print("[OpenRouter] Timeout (45s) - API not responding, using fallback")
            return ""
        except requests.exceptions.ConnectionError:
            print("[OpenRouter] Connection failed - falling back to local mode")
            return ""
        except Exception as e:
            print(f"[OpenRouter error] {e}")
            return ""

    # ── Hugging Face Transformers (FREE, CPU mode) ─────────────────────────────
    def _query_huggingface(self, prompt: str) -> str:
        """Query HF model (local only, no internet calls)."""
        try:
            if not self._hf_model:
                return ""
            result = self._hf_model(prompt, max_length=1500, do_sample=False)
            return result[0]["generated_text"]
        except Exception as e:
            print(f"[HF error] {e}")
            return ""

    def _stream_huggingface(self, prompt: str) -> Generator[str, None, None]:
        """Stream from HF model (note: HF doesn't stream, so yield full result)."""
        try:
            result = self._query_huggingface(prompt)
            yield result
        except Exception as e:
            print(f"[HF stream error] {e}")
            yield ""

    # ── Fallback (no LLM available) ──────────────────────────────────────────
    def _fallback_answer(self, query: str, chunks: List[Dict]) -> str:
        """
        Smart extractive answer: return most relevant chunks with key sentences.
        Used when no local LLM is available.
        """
        if not chunks:
            return "No context available. Please upload documents first."
        
        # Sort chunks by relevance score (already sorted by vector search, but verify)
        sorted_chunks = sorted(chunks, key=lambda c: c.get("score", 0), reverse=True)
        top_chunks = sorted_chunks[:3]  # Take top 3 most relevant
        
        response_lines = [
            f"📚 **Analysis from threat intelligence documents:**\n",
        ]
        
        # IOC patterns for better extraction
        ioc_patterns = {
            "IP Address": r"\b(?:(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\.){3}(?:25[0-5]|2[0-4]\d|[01]?\d\d?)\b",
            "MAC Address": r"(?:[0-9A-Fa-f]{2}[:-]){5}(?:[0-9A-Fa-f]{2})",
            "Domain": r"(?:[a-zA-Z0-9](?:[a-zA-Z0-9\-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}",
            "CVE": r"CVE-\d{4}-\d{4,7}",
            "Hash": r"\b[0-9a-fA-F]{32}\b|\b[0-9a-fA-F]{40}\b|\b[0-9a-fA-F]{64}\b",
        }
        
        query_lower = query.lower()
        
        # Check what the query is looking for
        is_asking_for_iocs = any(term in query_lower for term in 
                                  ["ip", "mac", "cve", "hash", "domain", "threat", "ioc", "indicator"])
        
        for idx, chunk in enumerate(top_chunks, 1):
            src = chunk.get("source", "unknown")
            score = chunk.get("score", 0)
            text = chunk.get("text", "")
            
            response_lines.append(f"\n**[Result {idx}]** {src} *(Relevance: {score:.2%})*")
            response_lines.append("-" * 50)
            
            # If looking for IOCs, extract and highlight them
            if is_asking_for_iocs:
                found_iocs = False
                for ioc_type, pattern in ioc_patterns.items():
                    matches = re.findall(pattern, text)
                    if matches:
                        unique_matches = list(set(matches))[:5]  # Limit to 5
                        response_lines.append(f"\n**{ioc_type}:** " + ", ".join(f"`{m}`" for m in unique_matches))
                        found_iocs = True
                
                if found_iocs:
                    # Also show relevant sentences
                    sentences = re.split(r"(?<=[.!?])\s+", text)
                    relevant_sents = [s for s in sentences if any(term in s.lower() for term in query.lower().split())][:2]
                    if relevant_sents:
                        response_lines.append("\n**Context:**")
                        for sent in relevant_sents:
                            response_lines.append(f"• {sent.strip()}")
                else:
                    # No IOCs found, show beginning of chunk
                    response_lines.append(text[:400] + "…")
            else:
                # General query - show relevant sentences
                sentences = re.split(r"(?<=[.!?])\s+", text)
                keywords = set(query.lower().split()) - {"the", "a", "an", "is", "are", "what", "where", "when", "how", "why", "if", "and", "or", "not"}
                
                relevant_sents = []
                for sent in sentences:
                    sent_lower = sent.lower()
                    if any(kw in sent_lower for kw in keywords):
                        relevant_sents.append(sent.strip())
                
                if relevant_sents:
                    response_lines.extend(relevant_sents[:3])
                else:
                    # No relevant sentences, show chunk start
                    response_lines.append(text[:400] + "…")
        
        response_lines.append("\n" + "=" * 50)
        response_lines.append("💡 *Extracted from indexed documents using semantic search.*")
        
        return "\n".join(response_lines)
