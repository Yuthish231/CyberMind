"""
CyberMind Evaluation Script
Benchmarks answer accuracy on a curated cybersecurity QA dataset.
Target: >85% accuracy on semantic similarity scoring.

Usage:
    python evaluate.py --report path/to/report.pdf
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import List, Dict, Tuple

sys.path.insert(0, str(Path(__file__).parent))

from utils.document_processor import DocumentProcessor
from utils.vector_store        import VectorStore
from utils.llm_handler         import LLMHandler


# ── Sample QA benchmark (cybersecurity domain) ────────────────────────────────
SAMPLE_QA: List[Dict] = [
    {
        "question": "What is APT28?",
        "keywords": ["apt28","fancy bear","russia","gru","phishing","spearphishing"],
    },
    {
        "question": "What is Cobalt Strike used for?",
        "keywords": ["cobalt strike","beacon","c2","command and control","lateral movement","penetration"],
    },
    {
        "question": "Explain the WannaCry ransomware attack.",
        "keywords": ["wannacry","ransomware","eternalblue","smb","nsa","nhs","spread"],
    },
    {
        "question": "What does CVE stand for and how is it used?",
        "keywords": ["common vulnerabilities","exposures","cve","nvd","nist","vulnerability"],
    },
    {
        "question": "What are Indicators of Compromise (IOCs)?",
        "keywords": ["indicator","compromise","ioc","ip","hash","domain","malware","threat"],
    },
    {
        "question": "Describe the MITRE ATT&CK framework.",
        "keywords": ["mitre","att&ck","tactic","technique","adversary","ttp","matrix"],
    },
    {
        "question": "What is a supply chain attack?",
        "keywords": ["supply chain","solarwinds","sunburst","third party","vendor","backdoor"],
    },
    {
        "question": "How does phishing work?",
        "keywords": ["phishing","email","credential","social engineering","link","malicious"],
    },
    {
        "question": "What is lateral movement in cyber attacks?",
        "keywords": ["lateral movement","pivot","network","credential","pass the hash","admin"],
    },
    {
        "question": "Explain privilege escalation.",
        "keywords": ["privilege","escalation","admin","root","uac","bypass","local","kernel"],
    },
]


def _keyword_score(answer: str, keywords: List[str]) -> float:
    """Fraction of expected keywords present in the answer (case-insensitive)."""
    answer_lower = answer.lower()
    hits = sum(1 for kw in keywords if kw.lower() in answer_lower)
    return hits / len(keywords) if keywords else 0.0


def _length_penalty(answer: str) -> float:
    """Penalise very short or error answers."""
    words = len(answer.split())
    if words < 10:
        return 0.0
    if words < 30:
        return 0.5
    return 1.0


def run_evaluation(
    qa_pairs:   List[Dict],
    vector_store: VectorStore,
    llm:          LLMHandler,
    top_k:        int = 5,
    verbose:      bool = True,
) -> Dict:
    scores: List[float] = []
    results: List[Dict] = []

    for i, qa in enumerate(qa_pairs, 1):
        question = qa["question"]
        keywords = qa.get("keywords", [])

        chunks = vector_store.search(question, top_k=top_k)
        answer = llm.query(question, chunks)

        kw_score  = _keyword_score(answer, keywords)
        len_score = _length_penalty(answer)
        final     = 0.7 * kw_score + 0.3 * len_score

        scores.append(final)
        results.append({
            "q":          question,
            "score":      round(final, 3),
            "kw_score":   round(kw_score, 3),
            "len_score":  len_score,
            "answer_len": len(answer.split()),
        })

        if verbose:
            bar = "█" * int(final * 20) + "░" * (20 - int(final * 20))
            print(f"[{i:2d}/{len(qa_pairs)}] {question[:55]:<55} [{bar}] {final:.1%}")

    avg_score = sum(scores) / len(scores) if scores else 0.0
    passed    = avg_score >= 0.85

    summary = {
        "average_score":     round(avg_score, 4),
        "target":            0.85,
        "passed":            passed,
        "questions_tested":  len(qa_pairs),
        "details":           results,
    }

    print("\n" + "═" * 60)
    print(f"  CyberMind Evaluation Results")
    print("═" * 60)
    print(f"  Questions : {len(qa_pairs)}")
    print(f"  Avg Score : {avg_score:.1%}")
    print(f"  Target    : 85%")
    print(f"  Status    : {'✅ PASSED' if passed else '❌ BELOW TARGET'}")
    print("═" * 60)

    return summary


def main():
    parser = argparse.ArgumentParser(description="CyberMind QA Evaluator")
    parser.add_argument("--report", nargs="+", help="Path(s) to threat report PDF/TXT files")
    parser.add_argument("--top-k", type=int, default=5, help="Retrieval top-k (default: 5)")
    parser.add_argument("--output", default="eval_results.json", help="Output JSON path")
    args = parser.parse_args()

    print("🛡️  CyberMind Evaluation Suite")
    print("Initialising components…")

    dp  = DocumentProcessor()
    vs  = VectorStore()
    vs.clear()
    llm = LLMHandler()

    # Ingest provided reports
    if args.report:
        for fpath in args.report:
            p = Path(fpath)
            if not p.exists():
                print(f"[WARN] File not found: {fpath}")
                continue
            try:
                with open(p, "rb") as f:
                    data = f.read()
                chunks = dp.process_file(data, p.name)
                vs.add_chunks(chunks)
                print(f"  Ingested: {p.name} ({len(chunks)} chunks)")
            except Exception as e:
                print(f"[ERROR] Failed to process {p.name}: {e}")
                continue
    else:
        print("[INFO] No reports provided. Running evaluation without document context.")
        print("       Answers will be graded on general knowledge coverage.\n")

    results = run_evaluation(SAMPLE_QA, vs, llm, top_k=args.top_k)

    out_path = Path(args.output)
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\n  Results saved → {out_path}")

    sys.exit(0 if results["passed"] else 1)


if __name__ == "__main__":
    main()
