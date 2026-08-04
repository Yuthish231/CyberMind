"""
RAG Pipeline Orchestrator
Coordinates: query expansion → hybrid search → re-ranking → context compression → LLM generation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Generator, List, Optional

from backend.config.settings import Settings, get_settings
from backend.embeddings.base import EmbeddingProtocol
from backend.llm.base import LLMProtocol, Message
from backend.rag.context_compression import compress_context
from backend.rag.hybrid_search import HybridSearcher
from backend.rag.query_expansion import expand_query, generate_multi_queries
from backend.rag.reranker import CrossEncoderReranker
from backend.vectorstore.base import MetadataFilter, SearchResult, VectorStoreProtocol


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


@dataclass
class RAGResult:
    """Complete RAG pipeline output."""

    answer: str
    sources: List[SearchResult]
    reranked_sources: List[SearchResult]
    confidence: float
    expanded_query: str
    metadata: Dict[str, Any] = field(default_factory=dict)


class RAGPipeline:
    """
    Full RAG pipeline with:
    - Query expansion
    - Hybrid search (BM25 + Dense + RRF)
    - Cross-encoder re-ranking
    - Context compression
    - LLM generation with citations
    - Confidence scoring
    """

    def __init__(
        self,
        embeddings: EmbeddingProtocol,
        vector_store: VectorStoreProtocol,
        llm: LLMProtocol,
        settings: Optional[Settings] = None,
    ):
        self.embeddings = embeddings
        self.vector_store = vector_store
        self.llm = llm
        self.settings = settings or get_settings()

        # Initialize optional components
        self.hybrid_searcher: Optional[HybridSearcher] = None
        self.reranker: Optional[CrossEncoderReranker] = None

        if self.settings.hybrid_search_enabled:
            self.hybrid_searcher = HybridSearcher(
                bm25_weight=self.settings.bm25_weight,
                dense_weight=self.settings.dense_weight,
            )

        if self.settings.reranker_enabled:
            try:
                self.reranker = CrossEncoderReranker(
                    model_name=self.settings.reranker_model
                )
            except Exception as e:
                print(f"[RAG] Reranker initialization failed: {e}")

    def query(
        self,
        user_query: str,
        history: Optional[List[Dict[str, str]]] = None,
        top_k: Optional[int] = None,
        metadata_filter: Optional[MetadataFilter] = None,
    ) -> RAGResult:
        """Execute full RAG pipeline synchronously."""
        top_k = top_k or self.settings.reranker_top_k
        history = history or []

        # Step 1: Query expansion
        expanded = expand_query(user_query) if self.settings.query_expansion_enabled else user_query

        # Step 2: Dense retrieval
        q_emb = self.embeddings.embed_query(expanded)
        dense_results = self.vector_store.search(
            query_embedding=q_emb,
            top_k=self.settings.search_top_k,
            metadata_filter=metadata_filter,
        )

        # Step 3: Hybrid search (BM25 + RRF)
        if self.hybrid_searcher and dense_results:
            results = self.hybrid_searcher.search(
                query=expanded,
                dense_results=dense_results,
                top_k=self.settings.search_top_k,
            )
        else:
            results = dense_results

        # Step 4: Re-ranking
        reranked = results
        if self.reranker and self.reranker.is_available and results:
            reranked = self.reranker.rerank(
                query=expanded,
                results=results,
                top_k=top_k,
            )
        else:
            reranked = results[:top_k]

        # Step 5: Context compression
        if self.settings.context_compression_enabled:
            reranked = compress_context(expanded, reranked, self.llm)

        # Step 6: Generate answer
        if not reranked:
            return RAGResult(
                answer="⚠️ No relevant documents found for your query. Please upload threat reports and try again.",
                sources=[],
                reranked_sources=[],
                confidence=0.0,
                expanded_query=expanded,
            )

        messages = self._build_messages(user_query, reranked, history)
        response = self.llm.generate(messages)

        # Step 7: Compute confidence
        confidence = self._compute_confidence(reranked, response.text)

        return RAGResult(
            answer=response.text if response.text else self._fallback_answer(user_query, reranked),
            sources=dense_results,
            reranked_sources=reranked,
            confidence=confidence,
            expanded_query=expanded,
            metadata={"provider": response.provider, "model": response.model},
        )

    def stream(
        self,
        user_query: str,
        history: Optional[List[Dict[str, str]]] = None,
        top_k: Optional[int] = None,
        metadata_filter: Optional[MetadataFilter] = None,
    ) -> Generator[str | RAGResult, None, None]:
        """
        Stream RAG pipeline — yields tokens, then yields final RAGResult.
        """
        top_k = top_k or self.settings.reranker_top_k
        history = history or []

        expanded = expand_query(user_query) if self.settings.query_expansion_enabled else user_query

        q_emb = self.embeddings.embed_query(expanded)
        dense_results = self.vector_store.search(
            query_embedding=q_emb,
            top_k=self.settings.search_top_k,
            metadata_filter=metadata_filter,
        )

        if self.hybrid_searcher and dense_results:
            results = self.hybrid_searcher.search(expanded, dense_results, self.settings.search_top_k)
        else:
            results = dense_results

        reranked = results
        if self.reranker and self.reranker.is_available and results:
            reranked = self.reranker.rerank(expanded, results, top_k)
        else:
            reranked = results[:top_k]

        if self.settings.context_compression_enabled:
            reranked = compress_context(expanded, reranked, self.llm)

        if not reranked:
            yield "⚠️ No relevant documents found."
            return

        messages = self._build_messages(user_query, reranked, history)
        full_answer = ""
        for token in self.llm.stream(messages):
            full_answer += token
            yield token

        if not full_answer.strip():
            fallback = self._fallback_answer(user_query, reranked)
            yield fallback
            full_answer = fallback

        confidence = self._compute_confidence(reranked, full_answer)
        yield RAGResult(
            answer=full_answer,
            sources=dense_results,
            reranked_sources=reranked,
            confidence=confidence,
            expanded_query=expanded,
        )

    def add_to_hybrid_index(self, texts: List[str], metadatas: List[Dict[str, Any]]) -> None:
        """Add documents to the BM25 index for hybrid search."""
        if self.hybrid_searcher:
            self.hybrid_searcher.add_documents(texts, metadatas)

    # ── Internal helpers ──────────────────────────────────────────────────────

    def _build_messages(
        self,
        query: str,
        chunks: List[SearchResult],
        history: List[Dict[str, str]],
    ) -> List[Message]:
        messages = [Message(role="system", content=SYSTEM_PROMPT)]

        # Add conversation history (last 6 messages = 3 exchanges)
        for turn in history[-6:]:
            messages.append(Message(role=turn["role"], content=turn["content"]))

        # Build context block
        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            context_parts.append(
                f"[Context {i}] Source: {chunk.source} | Chunk #{chunk.chunk_id} | "
                f"Relevance: {chunk.score:.3f}\n{chunk.text}"
            )
        context_block = "\n\n---\n\n".join(context_parts)

        user_prompt = (
            f"=== RETRIEVED CONTEXT ===\n{context_block}\n=== END CONTEXT ===\n\n"
            f"User Query: {query}\n\n"
            f"Provide a detailed, well-cited answer based strictly on the context above."
        )
        messages.append(Message(role="user", content=user_prompt))
        return messages

    @staticmethod
    def _compute_confidence(results: List[SearchResult], answer: str) -> float:
        """Estimate answer confidence based on retrieval scores and answer quality."""
        if not results:
            return 0.0

        avg_score = sum(r.score for r in results) / len(results)
        max_score = max(r.score for r in results)

        # Penalize short answers
        word_count = len(answer.split())
        length_factor = min(word_count / 50, 1.0)

        # Check for uncertainty phrases
        uncertainty_phrases = [
            "not found", "insufficient", "no information",
            "unclear", "cannot determine", "not mentioned",
        ]
        answer_lower = answer.lower()
        uncertainty_penalty = sum(
            0.1 for phrase in uncertainty_phrases if phrase in answer_lower
        )

        confidence = (0.4 * avg_score + 0.4 * max_score + 0.2 * length_factor) - uncertainty_penalty
        return max(0.0, min(1.0, confidence))

    @staticmethod
    def _fallback_answer(query: str, chunks: List[SearchResult]) -> str:
        """Extract relevant content when LLM is unavailable."""
        import re

        parts = ["📚 **Analysis from threat intelligence documents:**\n"]
        for i, chunk in enumerate(chunks[:3], 1):
            parts.append(
                f"\n**[Result {i}]** {chunk.source} (Chunk {chunk.chunk_id}) "
                f"— Relevance: {chunk.score:.1%}"
            )
            parts.append("-" * 50)

            sentences = re.split(r"(?<=[.!?])\s+", chunk.text)
            keywords = set(query.lower().split()) - {
                "the", "a", "an", "is", "are", "what", "how", "why",
            }
            relevant = [s for s in sentences if any(kw in s.lower() for kw in keywords)]
            if relevant:
                parts.extend(relevant[:3])
            else:
                parts.append(chunk.text[:400] + "…")

        parts.append("\n" + "=" * 50)
        parts.append("💡 *Extracted from indexed documents using semantic search.*")
        return "\n".join(parts)
