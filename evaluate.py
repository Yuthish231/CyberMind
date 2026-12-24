"""
CyberMind Evaluation Script
Benchmarks the RAG pipeline (retrieval + answers) on the bundled threat reports.

Usage:
    python evaluate.py                                   # all bundled sample reports
    python evaluate.py --report pdfs/some_report.pdf     # only that report's questions
    python evaluate.py --report my.pdf --qa my_qa.json   # your own report and questions

A QA file is a JSON list of {"question": str, "keywords": [str, ...]}; a keyword is
counted when it appears in the answer.

Runs on a temporary index: documents indexed in the app are never touched.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.bootstrap import build_components  # noqa: E402
from backend.config.settings import Settings  # noqa: E402
from backend.evaluation.evaluator import RAGEvaluator  # noqa: E402
from backend.ingestion.processor import DocumentError  # noqa: E402

TARGET = 0.85

# Questions the bundled reports answer, by report.
SAMPLE_QA: dict[str, list[dict]] = {
    "CyberMind_Simulated_APT44_Threat_Report.pdf": [
        {
            "question": "Which vulnerability did APT44 exploit for initial access?",
            "keywords": ["CVE-2026-11894", "SSL-VPN"],
        },
        {
            "question": "What malware did the StealthViper operation deploy?",
            "keywords": ["ViperRAT", "BlackGuard"],
        },
        {
            "question": "Which IP address received the data APT44 exfiltrated?",
            "keywords": ["185.220.101.5"],
        },
        {
            "question": "How did the APT44 attackers escalate privileges?",
            "keywords": ["CVE-2025-49210", "SYSTEM"],
        },
    ],
    "CyberMind_Simulated_TI_Report.pdf": [
        {
            "question": "What vulnerability did APT-ShadowFox exploit?",
            "keywords": ["CVE-2026-1187", "VPN"],
        },
        {
            "question": "Which domains are linked to ShadowCrypt ransomware?",
            "keywords": ["secure-invoice-check", "vpn-update-portal"],
        },
    ],
    "CyberMind_Sample_Threat_Report.pdf": [
        {
            "question": "Which malware did APT-X use and what C2 server did it contact?",
            "keywords": ["DarkLoader", "192.168.45.10"],
        },
    ],
    "Threat_Report_Ransomware_Hospital.pdf": [
        {
            "question": "How did NightVenom get into the hospital network?",
            "keywords": ["remote desktop", "MedLock"],
        },
    ],
    "Threat_Report_Phishing_Campaign.pdf": [
        {
            "question": "Who ran the banking phishing campaign and what malware was used?",
            "keywords": ["SilentJackal", "CredStealX"],
        },
    ],
    "Threat_Report_Data_Exfiltration.pdf": [
        {
            "question": "Which group stole documents from the manufacturing company?",
            "keywords": ["RedWolf"],
        },
    ],
}


def main() -> int:
    for stream in (sys.stdout, sys.stderr):  # Windows consoles may default to cp1252
        stream.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="CyberMind QA Evaluator")
    parser.add_argument("--report", nargs="+", type=Path, help="Threat report files (PDF/TXT/MD)")
    parser.add_argument("--qa", type=Path, help="JSON file with your own questions")
    parser.add_argument("--top-k", type=int, default=5, help="Retrieval top-k (default: 5)")
    parser.add_argument("--output", type=Path, default=Path("eval_results.json"))
    args = parser.parse_args()

    reports = args.report or [PROJECT_ROOT / "pdfs" / name for name in SAMPLE_QA]
    if args.qa:
        qa_pairs = json.loads(args.qa.read_text(encoding="utf-8"))
    else:
        qa_pairs = [qa for path in reports for qa in SAMPLE_QA.get(path.name, [])]
    if not qa_pairs:
        parser.error("no built-in questions for these reports; pass your own with --qa")

    print("🛡️  CyberMind Evaluation Suite\nInitialising components…")
    with tempfile.TemporaryDirectory() as index_dir:
        comps = build_components(Settings(vectorstore_backend="faiss", vectorstore_path=index_dir))
        for path in reports:
            try:
                _, _, stats = comps.doc_service.ingest_file(path.read_bytes(), path.name)
            except (OSError, DocumentError) as exc:
                parser.error(f"{path}: {exc}")
            print(f"  Ingested: {path.name} ({stats.get('num_chunks', 0)} chunks)")
        print(f"  LLM: {comps.llm.provider_name} ({comps.llm.model_name})\n")
        results = RAGEvaluator(comps.rag).evaluate(qa_pairs, top_k=args.top_k)

    score = results["avg_keyword_coverage"]
    results["target"] = TARGET
    results["passed"] = score >= TARGET
    print("\n" + "═" * 60)
    print(f"  Questions          : {results['num_questions']}")
    print(f"  Answer accuracy    : {score:.1%}  (target {TARGET:.0%})")
    print(f"  Faithfulness       : {results['avg_faithfulness']:.1%}")
    print(f"  Context precision  : {results['avg_context_precision']:.1%}")
    print(f"  Recall@{args.top_k}           : {results['avg_recall_at_k']:.1%}")
    print(f"  MRR                : {results['avg_mrr']:.3f}")
    print(f"  Status             : {'✅ PASSED' if results['passed'] else '❌ BELOW TARGET'}")
    print("═" * 60)

    args.output.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\n  Results saved → {args.output}")
    return 0 if results["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
