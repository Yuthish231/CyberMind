"""
Ingestion — Document Processor
Extracts and cleans text from PDF / TXT / Markdown threat reports.
"""

from __future__ import annotations

import io
import logging
import re
import unicodedata
from pathlib import Path

logger = logging.getLogger(__name__)


class DocumentError(ValueError):
    """The file cannot be ingested; the message is safe to show to the user."""


class DocumentProcessor:
    """Ingest PDF / TXT files, clean text, return raw text for chunking."""

    # Page furniture. Only these phrases are removed: the rest of the line stays, so
    # "Stole confidential files, sent to 45.77.1.9" keeps its indicator.
    _NOISE = re.compile(
        r"\bpage\s+\d+\s+of\s+\d+\b|^\s*page\s+\d+\s*$|\btlp\s*:\s*\w+(?:\+strict)?\b"
        r"|^\s*(?:copyright\s*)?(?:©|\(c\))\s*(?:copyright\b)?.{0,80}$|\ball\s+rights\s+reserved\b\.?"
        r"|(?:^|(?<=\|))\s*confidential\s*(?=$|\|)",
        re.IGNORECASE,
    )
    # PDF exports use typographic characters that would break identifiers such as
    # CVE‑2021‑40444 (non-breaking hyphens) apart.
    _TYPOGRAPHY = str.maketrans(
        {
            **dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212", "-"),
            **dict.fromkeys("\u2018\u2019\u201a\u2032", "'"),
            **dict.fromkeys("\u201c\u201d\u201e\u2033", '"'),
            **dict.fromkeys("\u00ad\u200b\u200c\u200d\u2060\ufeff"),  # invisible: delete
        }
    )

    def process_file(self, file_bytes: bytes, filename: str) -> str:
        """Extract and clean text from a file. Returns cleaned text string."""
        ext = Path(filename).suffix.lower()
        if ext == ".pdf":
            raw = self._extract_pdf(file_bytes)
        elif ext in {".txt", ".md"}:
            raw = self._decode(file_bytes)
        else:
            raise DocumentError(f"Unsupported file type: {ext or 'no extension'}")
        text = self._clean_text(raw)
        if not text:
            hint = " (scanned PDFs need OCR first)" if ext == ".pdf" else ""
            raise DocumentError(f"No readable text found in the file{hint}")
        return text

    @staticmethod
    def _decode(data: bytes) -> str:
        if data.startswith((b"\xff\xfe", b"\xfe\xff")):  # Notepad / PowerShell "Unicode"
            return data.decode("utf-16", errors="replace")
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return data.decode("cp1252", errors="replace")

    @staticmethod
    def _extract_pdf(file_bytes: bytes) -> str:
        """Try pdfplumber, then PyMuPDF if that fails or finds no text."""

        def with_pdfplumber() -> str:
            import pdfplumber

            with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
                return "\n\n".join(page.extract_text() or "" for page in pdf.pages)

        def with_pymupdf() -> str:
            import pymupdf

            with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
                if doc.needs_pass:
                    raise DocumentError("The PDF is password-protected")
                return "\n\n".join(page.get_text("text") for page in doc)

        failures = 0
        for extract in (with_pdfplumber, with_pymupdf):
            try:
                text = extract()
            except DocumentError:
                raise
            except Exception as exc:
                logger.warning("%s could not read the PDF: %s", extract.__name__, exc)
                failures += 1
                continue
            if text.strip():
                return text
        if failures == 2:
            raise DocumentError("The PDF is damaged or not a real PDF")
        return ""

    def _clean_text(self, text: str) -> str:
        """Drop page furniture and control characters, keeping the line structure."""
        text = unicodedata.normalize("NFKC", text).translate(self._TYPOGRAPHY)
        lines = []
        for line in text.splitlines():
            line = "".join(c if c.isprintable() else " " for c in line)
            line = " ".join(self._NOISE.sub(" ", line).split()).strip("| ")
            if len(line) >= 2:
                lines.append(line)
        return "\n".join(lines)
