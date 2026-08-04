"""
CyberMind Evaluation Module
Advanced metrics: Precision@K, Recall@K, MRR, MAP, nDCG, Faithfulness, Context Precision.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from backend.rag.pipeline import RAGPipeline


class RAGEvaluator:
    """Evaluates RAG pipeline with advanced IR metrics."""

    def __init__(self, rag_pipeline: RAGPipeline):
        self.rag = rag_pipeline

    def evaluate(
        self,
        qa_pairs: List[Dict[str, Any]],
        top_k: int = 5,
        verbose: bool = True,
    ) -> Dict[str, Any]:
        """Run full evaluation suite over QA pairs."""
        results = []

        for i, qa in enumerate(qa_pairs, 1):
            question = qa["question"]
            expected_keywords = qa.get("keywords", [])
            relevant_docs = qa.get("relevant_docs", [])

            rag_result = self.rag.query(question, top_k=top_k)

            # Compute metrics
            retrieved_texts = [s.text for s in rag_result.reranked_sources]
            retrieved_sources = [s.source for s in rag_result.reranked_sources]
            retrieved_scores = [s.score for s in rag_result.reranked_sources]

            kw_score = self._keyword_coverage(rag_result.answer, expected_keywords)
            length_score = self._length_quality(rag_result.answer)
            faithfulness = self._faithfulness(rag_result.answer, retrieved_texts)
            context_precision = self._context_precision(question, retrieved_texts, expected_keywords)

            # Binary relevance for IR metrics
            relevance = self._compute_relevance(retrieved_texts, expected_keywords)
            precision_at_k = self._precision_at_k(relevance, top_k)
            recall_at_k = self._recall_at_k(relevance, len(expected_keywords))
            mrr = self._mrr(relevance)
            ndcg = self._ndcg(relevance, top_k)

            composite = (
                0.25 * kw_score + 0.15 * length_score + 0.20 * faithfulness
                + 0.15 * precision_at_k + 0.10 * mrr + 0.15 * context_precision
            )

            result = {
                "question": question,
                "composite_score": round(composite, 4),
                "keyword_coverage": round(kw_score, 4),
                "length_quality": round(length_score, 4),
                "faithfulness": round(faithfulness, 4),
                "context_precision": round(context_precision, 4),
                "precision_at_k": round(precision_at_k, 4),
                "recall_at_k": round(recall_at_k, 4),
                "mrr": round(mrr, 4),
                "ndcg": round(ndcg, 4),
                "confidence": round(rag_result.confidence, 4),
                "answer_words": len(rag_result.answer.split()),
            }
            results.append(result)

            if verbose:
                bar = "█" * int(composite * 20) + "░" * (20 - int(composite * 20))
                print(f"[{i:2d}/{len(qa_pairs)}] {question[:50]:<50} [{bar}] {composite:.1%}")

        # Aggregate
        avg = lambda key: sum(r[key] for r in results) / len(results) if results else 0.0
        summary = {
            "num_questions": len(qa_pairs),
            "avg_composite": round(avg("composite_score"), 4),
            "avg_keyword_coverage": round(avg("keyword_coverage"), 4),
            "avg_faithfulness": round(avg("faithfulness"), 4),
            "avg_context_precision": round(avg("context_precision"), 4),
            "avg_precision_at_k": round(avg("precision_at_k"), 4),
            "avg_recall_at_k": round(avg("recall_at_k"), 4),
            "avg_mrr": round(avg("mrr"), 4),
            "avg_ndcg": round(avg("ndcg"), 4),
            "avg_confidence": round(avg("confidence"), 4),
            "passed": avg("composite_score") >= 0.70,
            "details": results,
        }
        return summary

    # ── Metrics ───────────────────────────────────────────────────────────────

    @staticmethod
    def _keyword_coverage(answer: str, keywords: List[str]) -> float:
        if not keywords:
            return 1.0
        answer_lower = answer.lower()
        hits = sum(1 for kw in keywords if kw.lower() in answer_lower)
        return hits / len(keywords)

    @staticmethod
    def _length_quality(answer: str) -> float:
        words = len(answer.split())
        if words < 10:
            return 0.0
        if words < 30:
            return 0.5
        return 1.0

    @staticmethod
    def _faithfulness(answer: str, contexts: List[str]) -> float:
        """Check if answer content is grounded in retrieved contexts."""
        if not contexts or not answer:
            return 0.0
        combined_context = " ".join(contexts).lower()
        answer_words = set(answer.lower().split())
        stop_words = {"the", "a", "an", "is", "are", "was", "were", "be", "and", "or", "in", "of", "to", "for"}
        content_words = answer_words - stop_words
        if not content_words:
            return 0.5
        grounded = sum(1 for w in content_words if w in combined_context)
        return grounded / len(content_words)

    @staticmethod
    def _context_precision(query: str, contexts: List[str], keywords: List[str]) -> float:
        """How precise are the retrieved contexts for the query."""
        if not contexts or not keywords:
            return 0.0
        relevant_count = 0
        for ctx in contexts:
            ctx_lower = ctx.lower()
            if any(kw.lower() in ctx_lower for kw in keywords):
                relevant_count += 1
        return relevant_count / len(contexts)

    @staticmethod
    def _compute_relevance(texts: List[str], keywords: List[str]) -> List[int]:
        """Binary relevance for each retrieved document."""
        relevance = []
        for text in texts:
            text_lower = text.lower()
            is_relevant = any(kw.lower() in text_lower for kw in keywords)
            relevance.append(1 if is_relevant else 0)
        return relevance

    @staticmethod
    def _precision_at_k(relevance: List[int], k: int) -> float:
        if not relevance:
            return 0.0
        return sum(relevance[:k]) / min(k, len(relevance))

    @staticmethod
    def _recall_at_k(relevance: List[int], total_relevant: int) -> float:
        if total_relevant == 0:
            return 0.0
        return sum(relevance) / total_relevant

    @staticmethod
    def _mrr(relevance: List[int]) -> float:
        for i, r in enumerate(relevance):
            if r == 1:
                return 1.0 / (i + 1)
        return 0.0

    @staticmethod
    def _ndcg(relevance: List[int], k: int) -> float:
        if not relevance:
            return 0.0
        dcg = sum(r / math.log2(i + 2) for i, r in enumerate(relevance[:k]))
        ideal = sorted(relevance, reverse=True)[:k]
        idcg = sum(r / math.log2(i + 2) for i, r in enumerate(ideal))
        return dcg / idcg if idcg > 0 else 0.0
