"""
Document Processor
Handles ingestion and preprocessing of PDF / TXT threat intelligence reports.
"""

import re
import io
from pathlib import Path
from typing import List, Dict, Any

# ── Optional heavy imports (graceful fallback) ────────────────────────────────
try:
    import pdfplumber
    PDF_BACKEND = "pdfplumber"
except ImportError:
    try:
        import fitz  # PyMuPDF
        PDF_BACKEND = "pymupdf"
    except ImportError:
        PDF_BACKEND = None


class DocumentProcessor:
    """Ingests PDF / TXT files, cleans text, and returns overlapping chunks."""

    # Chunking defaults
    CHUNK_SIZE    = 2000  # words (significantly increased for longer, meaningful sections)
    CHUNK_OVERLAP = 300   # 30% overlap for better context continuity

    # ── Noise patterns to strip ───────────────────────────────────────────────
    _NOISE = re.compile(
        r"(page\s+\d+(\s+of\s+\d+)?|copyright\s+©.*|all\s+rights\s+reserved.*"
        r"|confidential.*|tlp\s*:\s*\w+)",
        re.IGNORECASE,
    )

    # ─────────────────────────────────────────────────────────────────────────
    def process_file(self, file_bytes: bytes, filename: str) -> List[Dict[str, Any]]:
        """
        Main entry point.  Returns a list of chunk dicts:
            { "text": str, "source": str, "chunk_id": int }
        """
        print(f"[DocProcessor.process] Processing file: {filename} ({len(file_bytes)} bytes)")
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            print(f"[DocProcessor.process] Extracting PDF content...")
            raw_text = self._extract_pdf(file_bytes, filename)
        elif ext in {".txt", ".md"}:
            print(f"[DocProcessor.process] Reading text file...")
            raw_text = file_bytes.decode("utf-8", errors="replace")
        else:
            raise ValueError(f"Unsupported file type: {ext}")

        print(f"[DocProcessor.process] Extracted text length: {len(raw_text)} chars")
        cleaned  = self._clean_text(raw_text)
        print(f"[DocProcessor.process] Cleaned text length: {len(cleaned)} chars")
        chunks   = self._chunk_text(cleaned, filename)
        print(f"[DocProcessor.process] Created {len(chunks)} chunks")
        return chunks

    # ── PDF extraction ────────────────────────────────────────────────────────
    def _extract_pdf(self, file_bytes: bytes, filename: str) -> str:
        if PDF_BACKEND == "pdfplumber":
            return self._extract_pdfplumber(file_bytes)
        elif PDF_BACKEND == "pymupdf":
            return self._extract_pymupdf(file_bytes)
        else:
            # Fallback: treat as plain text (won't work well but won't crash)
            return file_bytes.decode("utf-8", errors="replace")

    def _extract_pdfplumber(self, file_bytes: bytes) -> str:
        import pdfplumber
        pages = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                txt = page.extract_text()
                if txt:
                    pages.append(txt)
        return "\n\n".join(pages)

    def _extract_pymupdf(self, file_bytes: bytes) -> str:
        import fitz
        doc   = fitz.open(stream=file_bytes, filetype="pdf")
        pages = [page.get_text("text") for page in doc]
        doc.close()
        return "\n\n".join(pages)

    # ── Text cleaning ─────────────────────────────────────────────────────────
    def _clean_text(self, text: str) -> str:
        # Remove noise lines
        lines   = text.splitlines()
        cleaned = []
        print(f"[DocProcessor.clean] Starting with {len(lines)} lines")
        for i, line in enumerate(lines):
            line = line.strip()
            if not line:
                continue
            if self._NOISE.search(line):
                print(f"[DocProcessor.clean] Skipping noise line {i}: {line[:50]}...")
                continue
            # Keep lines >= 2 chars (headers are important)
            if len(line) < 2:
                continue
            cleaned.append(line)
        print(f"[DocProcessor.clean] After cleaning: {len(cleaned)} lines remain")

        text = " ".join(cleaned)

        # Normalise whitespace
        text = re.sub(r"\s{2,}", " ", text)
        # Remove non-printable characters
        text = re.sub(r"[^\x20-\x7E\n]", " ", text)
        return text.strip()

    # ── Chunking ──────────────────────────────────────────────────────────────
    def _chunk_text(self, text: str, source: str) -> List[Dict[str, Any]]:
        words  = text.split()
        chunks = []
        start  = 0
        idx    = 0
        print(f"[DocProcessor.chunk] Creating chunks from {len(words)} words (source: {source})")

        while start < len(words):
            end   = min(start + self.CHUNK_SIZE, len(words))
            chunk = " ".join(words[start:end])
            chunks.append({
                "text":     chunk,
                "source":   source,
                "chunk_id": idx,
            })
            start += self.CHUNK_SIZE - self.CHUNK_OVERLAP
            idx   += 1

        print(f"[DocProcessor.chunk] Created {len(chunks)} chunks from {source}")
        return chunks

    # ── Helpers ───────────────────────────────────────────────────────────────
    @staticmethod
    def get_stats(chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
        total_words = sum(len(c["text"].split()) for c in chunks)
        return {
            "num_chunks":  len(chunks),
            "total_words": total_words,
            "avg_chunk":   total_words // max(len(chunks), 1),
        }
