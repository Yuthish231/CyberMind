"""
Ingestion — Document Processor
Refactored from utils/document_processor.py with enhanced PDF support.
"""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Any, Dict, List


class DocumentProcessor:
    """Ingest PDF / TXT files, clean text, return raw text for chunking."""

    _NOISE = re.compile(
        r"(page\s+\d+(\s+of\s+\d+)?|copyright\s+©.*|all\s+rights\s+reserved.*"
        r"|confidential.*|tlp\s*:\s*\w+)",
        re.IGNORECASE,
    )

    def process_file(self, file_bytes: bytes, filename: str) -> str:
        """Extract and clean text from a file. Returns cleaned text string."""
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            raw = self._extract_pdf(file_bytes)
        elif ext in {".txt", ".md"}:
            raw = file_bytes.decode("utf-8", errors="replace")
        else:
            raise ValueError(f"Unsupported file type: {ext}")
        return self._clean_text(raw)

    def _extract_pdf(self, file_bytes: bytes) -> str:
        # Try pdfplumber first, then PyMuPDF
        try:
            import pdfplumber
            pages = []
            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                for page in pdf.pages:
                    txt = page.extract_text()
                    if txt:
                        pages.append(txt)
            return "\n\n".join(pages)
        except ImportError:
            pass

        try:
            import fitz
            doc = fitz.open(stream=file_bytes, filetype="pdf")
            pages = [page.get_text("text") for page in doc]
            doc.close()
            return "\n\n".join(pages)
        except ImportError:
            pass

        return file_bytes.decode("utf-8", errors="replace")

    def _clean_text(self, text: str) -> str:
        lines = text.splitlines()
        cleaned = []
        for line in lines:
            line = line.strip()
            if not line or len(line) < 2:
                continue
            if self._NOISE.search(line):
                continue
            cleaned.append(line)
        text = " ".join(cleaned)
        text = re.sub(r"\s{2,}", " ", text)
        text = re.sub(r"[^\x20-\x7E\n]", " ", text)
        return text.strip()
